"""Authenticated Unix-domain-socket IPC server for the FLOWSIGHT local engine."""

from __future__ import annotations

import argparse
import asyncio
import base64
import binascii
import hmac
import json
import os
import platform
import resource
import secrets
import socket as stdlib_socket
import sys
import time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path

from pydantic import ValidationError

from .agent import AgentStep, SupervisedAgentSession
from .frame_store import FrameValidationError, TransientFrameStore
from .grounding import build_guided_plan, ground_target
from .ipc_schema import (
    MAX_IPC_MESSAGE_BYTES,
    SCHEMA_VERSION,
    CaptureFramePayload,
    GroundTargetPayload,
    IPCEnvelope,
    IPCResponse,
    MessageType,
    PlanGuidancePayload,
)
from .planner import plan_sandbox_goal_structured
from .storage import TaskHistoryStore
from .temporal import FrameSnapshot, TemporalTimeline
from .tools import ToolExecutionError, ToolRegistry, validate_sandbox_root
from .vlm import OllamaLocalProvider

MAX_JSON_DEPTH = 32
_SENSITIVE_KEYS = {"auth_token", "image_base64", "password", "token", "secret"}


def _json_depth(obj: object, current: int = 1) -> int:
    if current > MAX_JSON_DEPTH:
        return current
    if isinstance(obj, dict):
        return max((_json_depth(v, current + 1) for v in obj.values()), default=current)
    if isinstance(obj, list):
        return max((_json_depth(v, current + 1) for v in obj), default=current)
    return current


def redact_payload(obj: object) -> object:
    """Redact sensitive tokens and raw image payloads before logging."""
    if isinstance(obj, dict):
        return {
            k: ("[REDACTED]" if k in _SENSITIVE_KEYS else redact_payload(v))
            for k, v in obj.items()
        }
    if isinstance(obj, list):
        return [redact_payload(v) for v in obj]
    return obj


def current_rss_mb() -> float:
    """Return current process resident set size in MiB (macOS ru_maxrss is bytes)."""
    ru = resource.getrusage(resource.RUSAGE_SELF)
    if sys.platform == "darwin":
        return round(ru.ru_maxrss / (1024 * 1024), 2)
    return round(ru.ru_maxrss / 1024, 2)


class FlowsightIPCServer:
    """Line-delimited JSON IPC server over a 0600 Unix domain socket."""

    def __init__(
        self,
        socket_path: Path,
        auth_token: str,
        max_message_bytes: int = MAX_IPC_MESSAGE_BYTES,
        db_path: Path | None = None,
        approved_sandbox_roots: list[Path] | None = None,
        bound_session_id: str | None = None,
    ) -> None:
        self.socket_path = socket_path
        self._auth_token = auth_token
        self.max_message_bytes = max_message_bytes
        self._started_at = time.monotonic()
        self._server: asyncio.AbstractServer | None = None
        self._shutdown_event = asyncio.Event()
        self._sessions: dict[str, SupervisedAgentSession] = {}
        self._store = TaskHistoryStore(db_path or Path("/tmp/flowsight-history.sqlite"))
        self._timeline = TemporalTimeline()
        self._frame_store = TransientFrameStore(ttl_seconds=30.0)
        self._vlm = OllamaLocalProvider()
        self._approved_sandbox_roots = approved_sandbox_roots or [
            Path("/tmp/flowsight-sandbox"),
            Path("/tmp"),
        ]
        self._bound_session_id: str | None = bound_session_id
        self._seen_request_ids: deque[str] = deque(maxlen=1024)

    async def start(self) -> None:
        self.socket_path.parent.mkdir(parents=True, exist_ok=True)
        if self.socket_path.exists():
            # Probe before unlinking: never unlink a socket owned by a live engine
            probe = stdlib_socket.socket(stdlib_socket.AF_UNIX, stdlib_socket.SOCK_STREAM)
            try:
                probe.settimeout(0.3)
                probe.connect(str(self.socket_path))
                raise RuntimeError(f"Active engine instance already owns socket: {self.socket_path}")
            except OSError:
                self.socket_path.unlink()
            finally:
                probe.close()

        self._server = await asyncio.start_unix_server(
            self._handle_client,
            path=str(self.socket_path),
            limit=self.max_message_bytes,
        )
        os.chmod(self.socket_path, 0o600)

    async def serve_forever(self) -> None:
        if self._server is None:
            await self.start()
        await self._shutdown_event.wait()
        await self.stop()

    async def stop(self) -> None:
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()
            self._server = None
        if self.socket_path.exists():
            self.socket_path.unlink()

    async def _handle_client(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
    ) -> None:
        try:
            while True:
                try:
                    raw_line = await reader.readline()
                except ValueError:
                    resp = IPCResponse(
                        request_id="unknown",
                        session_id="unknown",
                        status="error",
                        error="message_too_large",
                    )
                    await self._write_response(writer, resp)
                    break

                if not raw_line:
                    break

                if len(raw_line) > self.max_message_bytes:
                    resp = IPCResponse(
                        request_id="unknown",
                        session_id="unknown",
                        status="error",
                        error="message_too_large",
                    )
                    await self._write_response(writer, resp)
                    break

                resp = self._process_raw_message(raw_line)
                await self._write_response(writer, resp)
                if self._shutdown_event.is_set():
                    break
        finally:
            writer.close()
            try:
                await writer.wait_closed()
            except Exception:
                pass

    async def _write_response(
        self, writer: asyncio.StreamWriter, resp: IPCResponse
    ) -> None:
        data = (resp.model_dump_json() + "\n").encode("utf-8")
        writer.write(data)
        await writer.drain()

    def _process_raw_message(self, raw_line: bytes) -> IPCResponse:
        try:
            raw_obj = json.loads(raw_line.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return IPCResponse(
                request_id="unknown",
                session_id="unknown",
                status="error",
                error="invalid_json",
            )

        if _json_depth(raw_obj) > MAX_JSON_DEPTH:
            return IPCResponse(
                request_id="unknown",
                session_id="unknown",
                status="error",
                error="json_depth_exceeded",
            )

        try:
            envelope = IPCEnvelope.model_validate(raw_obj)
        except ValidationError as exc:
            req_id = str(raw_obj.get("request_id", "unknown")) if isinstance(raw_obj, dict) else "unknown"
            sess_id = str(raw_obj.get("session_id", "unknown")) if isinstance(raw_obj, dict) else "unknown"
            return IPCResponse(
                request_id=req_id,
                session_id=sess_id,
                status="error",
                error=f"schema_validation_failed: {exc.error_count()} error(s)",
            )

        if envelope.schema_version != SCHEMA_VERSION:
            return IPCResponse(
                request_id=envelope.request_id,
                session_id=envelope.session_id,
                status="error",
                error=f"unsupported_schema_version: {envelope.schema_version}",
            )

        if not hmac.compare_digest(envelope.auth_token, self._auth_token):
            return IPCResponse(
                request_id=envelope.request_id,
                session_id=envelope.session_id,
                status="error",
                error="unauthorized",
            )

        if self._bound_session_id is None:
            self._bound_session_id = envelope.session_id
        elif envelope.session_id != self._bound_session_id:
            return IPCResponse(
                request_id=envelope.request_id,
                session_id=envelope.session_id,
                status="error",
                error="session_mismatch",
            )

        if envelope.request_id in self._seen_request_ids:
            return IPCResponse(
                request_id=envelope.request_id,
                session_id=envelope.session_id,
                status="error",
                error="duplicate_request_id",
            )
        self._seen_request_ids.append(envelope.request_id)

        return self._dispatch(envelope)

    def _dispatch(self, envelope: IPCEnvelope) -> IPCResponse:
        if envelope.message_type == MessageType.PING:
            return IPCResponse(
                request_id=envelope.request_id,
                session_id=envelope.session_id,
                status="ok",
                payload={
                    "engine_version": "0.1.0",
                    "pid": os.getpid(),
                    "rss_mb": current_rss_mb(),
                    "uptime_s": round(time.monotonic() - self._started_at, 3),
                    "python_version": platform.python_version(),
                },
            )

        if envelope.message_type == MessageType.CAPTURE_FRAME:
            try:
                frame = CaptureFramePayload.model_validate(envelope.payload)
            except ValidationError as exc:
                return IPCResponse(
                    request_id=envelope.request_id,
                    session_id=envelope.session_id,
                    status="error",
                    error=f"invalid_capture_frame: {exc.error_count()} error(s)",
                )

            decoded_bytes = 0
            if frame.image_base64 is not None:
                try:
                    stored = self._frame_store.put(
                        frame_id=frame.frame_id,
                        app_name=frame.app_name,
                        window_title=frame.window_title,
                        pixel_width=frame.pixel_width,
                        pixel_height=frame.pixel_height,
                        display_scale=frame.display_scale,
                        image_format=frame.image_format,
                        image_base64=frame.image_base64,
                    )
                    decoded_bytes = len(stored.image_bytes)
                except FrameValidationError as exc:
                    return IPCResponse(
                        request_id=envelope.request_id,
                        session_id=envelope.session_id,
                        status="error",
                        error=f"invalid_image_frame: {exc}",
                    )

            return IPCResponse(
                request_id=envelope.request_id,
                session_id=envelope.session_id,
                status="ok",
                payload={
                    "frame_id": frame.frame_id,
                    "app_name": frame.app_name,
                    "pixel_width": frame.pixel_width,
                    "pixel_height": frame.pixel_height,
                    "display_scale": frame.display_scale,
                    "coordinate_space": frame.bounds.coordinate_space.value,
                    "received_image_bytes": decoded_bytes,
                    "rss_mb": current_rss_mb(),
                    "received_at": datetime.now(timezone.utc).isoformat(),
                },
            )

        if envelope.message_type == MessageType.GROUND_TARGET:
            try:
                req = GroundTargetPayload.model_validate(envelope.payload)
            except ValidationError as exc:
                return IPCResponse(
                    request_id=envelope.request_id,
                    session_id=envelope.session_id,
                    status="error",
                    error=f"invalid_ground_target: {exc.error_count()} error(s)",
                )
            return IPCResponse(
                request_id=envelope.request_id,
                session_id=envelope.session_id,
                status="ok",
                payload=ground_target(req),
            )

        if envelope.message_type == MessageType.PLAN_GUIDANCE:
            try:
                req = PlanGuidancePayload.model_validate(envelope.payload)
            except ValidationError as exc:
                return IPCResponse(
                    request_id=envelope.request_id,
                    session_id=envelope.session_id,
                    status="error",
                    error=f"invalid_plan_guidance: {exc.error_count()} error(s)",
                )
            steps = [s.model_dump(mode="json") for s in build_guided_plan(req)]
            return IPCResponse(
                request_id=envelope.request_id,
                session_id=envelope.session_id,
                status="ok",
                payload={"steps": steps},
            )

        if envelope.message_type == MessageType.AGENT_PLAN_GOAL:
            goal = str(envelope.payload.get("goal", "")).strip()
            sandbox_str = str(envelope.payload.get("sandbox_root", "")).strip()
            if not goal or not sandbox_str:
                return IPCResponse(
                    request_id=envelope.request_id,
                    session_id=envelope.session_id,
                    status="error",
                    error="missing_goal_or_sandbox_root",
                )
            try:
                sandbox_root = validate_sandbox_root(Path(sandbox_str), self._approved_sandbox_roots)
            except ToolExecutionError as exc:
                return IPCResponse(
                    request_id=envelope.request_id,
                    session_id=envelope.session_id,
                    status="error",
                    error=str(exc),
                )
            sandbox_root.mkdir(parents=True, exist_ok=True)
            plan_res = plan_sandbox_goal_structured(goal, sandbox_root)
            if plan_res.status != "ready":
                return IPCResponse(
                    request_id=envelope.request_id,
                    session_id=envelope.session_id,
                    status="error",
                    error=f"{plan_res.status}: {plan_res.message}",
                )
            steps = plan_res.steps
            registry = ToolRegistry(sandbox_root=sandbox_root)
            session = SupervisedAgentSession(goal=goal, registry=registry)
            try:
                session.load_plan(steps)
            except ToolExecutionError as exc:
                return IPCResponse(
                    request_id=envelope.request_id,
                    session_id=envelope.session_id,
                    status="error",
                    error=str(exc),
                )
            # If the first step is low-risk (no approval needed), execute & verify immediately
            if session.state.value == "executing":
                session.step_once()
            self._sessions[session.task_id] = session
            self._store.save_task(session.task_id, session.goal, session.state.value, session.steps, session.verifications)
            return IPCResponse(
                request_id=envelope.request_id,
                session_id=envelope.session_id,
                status="ok",
                payload=self._session_snapshot(session),
            )

        if envelope.message_type == MessageType.AGENT_PLAN:
            try:
                goal = str(envelope.payload["goal"])
                sandbox_root = validate_sandbox_root(
                    Path(str(envelope.payload["sandbox_root"])),
                    self._approved_sandbox_roots,
                )
                raw_steps = envelope.payload["steps"]
                steps = [AgentStep.model_validate(s) for s in raw_steps]
            except (KeyError, ValidationError, TypeError, ToolExecutionError) as exc:
                return IPCResponse(
                    request_id=envelope.request_id,
                    session_id=envelope.session_id,
                    status="error",
                    error=f"invalid_agent_plan: {exc}",
                )

            registry = ToolRegistry(sandbox_root=sandbox_root)
            session = SupervisedAgentSession(goal=goal, registry=registry)
            try:
                session.load_plan(steps)
            except ToolExecutionError as exc:
                return IPCResponse(
                    request_id=envelope.request_id,
                    session_id=envelope.session_id,
                    status="error",
                    error=str(exc),
                )

            self._sessions[session.task_id] = session
            self._store.save_task(session.task_id, session.goal, session.state.value, session.steps, session.verifications)
            return IPCResponse(
                request_id=envelope.request_id,
                session_id=envelope.session_id,
                status="ok",
                payload=self._session_snapshot(session),
            )

        if envelope.message_type == MessageType.AGENT_APPROVE:
            task_id = str(envelope.payload.get("task_id", ""))
            session = self._sessions.get(task_id)
            if session is None:
                return IPCResponse(
                    request_id=envelope.request_id,
                    session_id=envelope.session_id,
                    status="error",
                    error=f"unknown_task: {task_id}",
                )
            approve = bool(envelope.payload.get("approve", False))
            if not approve:
                session.cancel()
            else:
                session.approve_current_step()
                session.step_once()
            self._store.save_task(session.task_id, session.goal, session.state.value, session.steps, session.verifications)
            return IPCResponse(
                request_id=envelope.request_id,
                session_id=envelope.session_id,
                status="ok",
                payload=self._session_snapshot(session),
            )

        if envelope.message_type == MessageType.AGENT_CANCEL:
            task_id = str(envelope.payload.get("task_id", ""))
            session = self._sessions.get(task_id)
            if session is None:
                return IPCResponse(
                    request_id=envelope.request_id,
                    session_id=envelope.session_id,
                    status="error",
                    error=f"unknown_task: {task_id}",
                )
            session.cancel()
            self._store.save_task(session.task_id, session.goal, session.state.value, session.steps, session.verifications)
            return IPCResponse(
                request_id=envelope.request_id,
                session_id=envelope.session_id,
                status="ok",
                payload=self._session_snapshot(session),
            )

        if envelope.message_type == MessageType.AGENT_HISTORY:
            action = str(envelope.payload.get("action", "list"))
            if action == "delete":
                self._store.delete_task(str(envelope.payload.get("task_id", "")))
            elif action == "clear":
                self._store.clear_all()
            return IPCResponse(
                request_id=envelope.request_id,
                session_id=envelope.session_id,
                status="ok",
                payload={"tasks": self._store.list_tasks()},
            )

        if envelope.message_type == MessageType.DETECT_TRANSITION:
            try:
                snap = FrameSnapshot.model_validate(envelope.payload)
            except ValidationError as exc:
                return IPCResponse(
                    request_id=envelope.request_id,
                    session_id=envelope.session_id,
                    status="error",
                    error=f"invalid_snapshot: {exc.error_count()} error(s)",
                )
            event = self._timeline.record(snap)
            return IPCResponse(
                request_id=envelope.request_id,
                session_id=envelope.session_id,
                status="ok",
                payload=event.model_dump(mode="json"),
            )

        if envelope.message_type == MessageType.TEMPORAL_SUMMARY:
            if envelope.payload.get("reset"):
                self._timeline.reset()
            events = [e.model_dump(mode="json") for e in self._timeline.recent(datetime.now(timezone.utc))]
            return IPCResponse(
                request_id=envelope.request_id,
                session_id=envelope.session_id,
                status="ok",
                payload={"events": events},
            )

        if envelope.message_type == MessageType.ASK_SCREEN:
            question = str(envelope.payload.get("question", "")).strip()
            app_name = str(envelope.payload.get("app_name", "Unknown"))
            frame_id = envelope.payload.get("frame_id")
            ocr_texts = [str(t) for t in envelope.payload.get("ocr_texts", [])]
            ax_labels = [str(a) for a in envelope.payload.get("ax_labels", [])]
            image_b64 = envelope.payload.get("image_base64")
            if not question:
                return IPCResponse(
                    request_id=envelope.request_id,
                    session_id=envelope.session_id,
                    status="error",
                    error="missing_question",
                )
            if not image_b64 and frame_id:
                stored = self._frame_store.get(str(frame_id))
                if stored is None:
                    return IPCResponse(
                        request_id=envelope.request_id,
                        session_id=envelope.session_id,
                        status="error",
                        error="frame_expired_or_missing",
                    )
                image_b64 = stored.image_base64
            vlm_resp = self._vlm.ask_screen(
                question=question,
                app_name=app_name,
                ocr_texts=ocr_texts,
                ax_labels=ax_labels,
                image_base64=image_b64,
            )
            return IPCResponse(
                request_id=envelope.request_id,
                session_id=envelope.session_id,
                status="ok",
                payload={
                    "answer": vlm_resp.answer,
                    "provider": vlm_resp.provider,
                    "model": vlm_resp.model,
                    "grounding_mode": vlm_resp.grounding_mode,
                    "image_analyzed": vlm_resp.image_analyzed,
                    "is_local": vlm_resp.is_local,
                    "uncertain": vlm_resp.uncertain,
                    "evidence_count": vlm_resp.evidence_count,
                },
            )

        if envelope.message_type == MessageType.SHUTDOWN:
            self._shutdown_event.set()
            return IPCResponse(
                request_id=envelope.request_id,
                session_id=envelope.session_id,
                status="ok",
                payload={"shutting_down": True},
            )

        return IPCResponse(
            request_id=envelope.request_id,
            session_id=envelope.session_id,
            status="error",
            error="unsupported_message_type",
        )

    @staticmethod
    def _session_snapshot(session: SupervisedAgentSession) -> dict:
        current = (
            session.steps[session.current_index].model_dump(mode="json")
            if session.current_index < len(session.steps)
            else None
        )
        return {
            "task_id": session.task_id,
            "goal": session.goal,
            "state": session.state.value,
            "current_index": session.current_index,
            "total_steps": len(session.steps),
            "current_step": current,
            "verifications": [v.model_dump(mode="json") for v in session.verifications],
            "error": session.error,
        }


def _load_token() -> str:
    token = os.environ.get("FLOWSIGHT_IPC_TOKEN", "").strip()
    if token:
        return token
    return secrets.token_urlsafe(32)


def main() -> None:
    parser = argparse.ArgumentParser(description="FLOWSIGHT local AI engine IPC server")
    parser.add_argument(
        "--socket",
        type=Path,
        default=Path(os.environ.get("FLOWSIGHT_IPC_SOCKET", "/tmp/flowsight-engine.sock")),
        help="Unix domain socket path",
    )
    args = parser.parse_args()
    token = _load_token()
    server = FlowsightIPCServer(socket_path=args.socket, auth_token=token)
    try:
        asyncio.run(server.serve_forever())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
