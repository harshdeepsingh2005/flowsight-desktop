"""Tests for Phase G (filesystem hardening) and Phase H (IPC security hardening)."""

from __future__ import annotations

import asyncio
import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pytest

from flowsight_engine.ipc_schema import SCHEMA_VERSION
from flowsight_engine.server import FlowsightIPCServer, redact_payload
from flowsight_engine.tools import ToolExecutionError, ToolRegistry, validate_sandbox_root


def test_unapproved_sandbox_root_rejected(tmp_path: Path):
    approved = [tmp_path / "approved"]
    approved[0].mkdir()
    with pytest.raises(ToolExecutionError):
        validate_sandbox_root(tmp_path / "other", approved)
    with pytest.raises(ToolExecutionError):
        validate_sandbox_root(Path("/etc"), approved)


def test_no_clobber_blocks_silent_overwrite_and_allows_explicit_overwrite(tmp_path: Path):
    reg = ToolRegistry(tmp_path)
    (tmp_path / "a.txt").write_text("new", encoding="utf-8")
    (tmp_path / "b.txt").write_text("existing", encoding="utf-8")

    with pytest.raises(ToolExecutionError, match="no-clobber"):
        reg.execute("move_file", {"source": "a.txt", "destination": "b.txt"})
    assert (tmp_path / "b.txt").read_text(encoding="utf-8") == "existing"

    with pytest.raises(ToolExecutionError, match="no-clobber"):
        reg.execute("rename_file", {"source": "a.txt", "destination": "b.txt"})

    reg.execute("rename_file", {"source": "a.txt", "destination": "b.txt", "overwrite": True})
    assert (tmp_path / "b.txt").read_text(encoding="utf-8") == "new"


def test_log_redaction_masks_tokens_and_images():
    sample = {
        "auth_token": "super-secret-token",
        "payload": {"image_base64": "iVBORw0KGgo=", "app_name": "Safari"},
    }
    redacted = redact_payload(sample)
    assert redacted["auth_token"] == "[REDACTED]"
    assert redacted["payload"]["image_base64"] == "[REDACTED]"
    assert redacted["payload"]["app_name"] == "Safari"


async def test_ipc_replay_session_binding_depth_and_active_socket_protection():
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="fs-sec-") as d:
        sock_path = Path(d) / "t.sock"
        token = "test-session-token-0123456789abcdef"
        server = FlowsightIPCServer(socket_path=sock_path, auth_token=token)
        await server.start()
        try:
            # Second server must refuse to unlink an active socket
            second = FlowsightIPCServer(socket_path=sock_path, auth_token=token)
            with pytest.raises(RuntimeError, match="Active engine"):
                await second.start()

            async def send_raw(obj: dict):
                reader, writer = await asyncio.open_unix_connection(str(sock_path))
                writer.write((json.dumps(obj) + "\n").encode("utf-8"))
                await writer.drain()
                raw = await reader.readline()
                writer.close()
                await writer.wait_closed()
                return json.loads(raw.decode("utf-8"))

            # Bind session to sess-A
            r1 = await send_raw({
                "schema_version": SCHEMA_VERSION,
                "request_id": "req-1",
                "session_id": "sess-A",
                "message_type": "ping",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "auth_token": token,
                "payload": {},
            })
            assert r1["status"] == "ok"

            # Replay same request_id -> rejected
            r_dup = await send_raw({
                "schema_version": SCHEMA_VERSION,
                "request_id": "req-1",
                "session_id": "sess-A",
                "message_type": "ping",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "auth_token": token,
                "payload": {},
            })
            assert r_dup["error"] == "duplicate_request_id"

            # Different session_id -> rejected
            r_sess = await send_raw({
                "schema_version": SCHEMA_VERSION,
                "request_id": "req-2",
                "session_id": "sess-B",
                "message_type": "ping",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "auth_token": token,
                "payload": {},
            })
            assert r_sess["error"] == "session_mismatch"

            # Excessive JSON depth -> rejected
            nested: dict = {"leaf": 1}
            for _ in range(40):
                nested = {"n": nested}
            r_depth = await send_raw({
                "schema_version": SCHEMA_VERSION,
                "request_id": "req-3",
                "session_id": "sess-A",
                "message_type": "ping",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "auth_token": token,
                "payload": nested,
            })
            assert r_depth["error"] == "json_depth_exceeded"
        finally:
            await server.stop()
