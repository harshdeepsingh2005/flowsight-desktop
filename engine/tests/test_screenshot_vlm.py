"""Tests for Phase B: transient FrameStore, real image-to-VLM path, TTL, and provenance."""

from __future__ import annotations

import asyncio
import base64
import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pytest

from flowsight_engine.frame_store import MAX_IMAGE_BYTES, FrameValidationError, TransientFrameStore
from flowsight_engine.ipc_schema import SCHEMA_VERSION
from flowsight_engine.server import FlowsightIPCServer
from flowsight_engine.vlm import OfflineEvidenceProvider, OllamaLocalProvider, VLMResponse, _is_remote_ollama_model

VALID_PNG_B64 = base64.b64encode(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR").decode("ascii")


def test_frame_store_ttl_expiration_and_validation():
    store = TransientFrameStore(ttl_seconds=10.0, max_frames=2)
    stored = store.put(
        frame_id="f1",
        app_name="Safari",
        window_title="Docs",
        pixel_width=1440,
        pixel_height=900,
        display_scale=2.0,
        image_format="png",
        image_base64=VALID_PNG_B64,
        now_monotonic=100.0,
    )
    assert stored.frame_id == "f1"
    assert store.get("f1", now_monotonic=105.0) is not None
    # Expired at t=111.0
    assert store.get("f1", now_monotonic=111.0) is None
    assert store.count(now_monotonic=111.0) == 0


def test_frame_store_rejects_oversized_and_invalid_headers():
    store = TransientFrameStore()
    with pytest.raises(FrameValidationError):
        store.put(
            frame_id="bad-hdr",
            app_name="Finder",
            window_title="",
            pixel_width=100,
            pixel_height=100,
            display_scale=1.0,
            image_format="png",
            image_base64=base64.b64encode(b"not-a-png").decode("ascii"),
        )

    huge_b64 = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * (MAX_IMAGE_BYTES + 10)).decode("ascii")
    with pytest.raises(FrameValidationError):
        store.put(
            frame_id="huge",
            app_name="Finder",
            window_title="",
            pixel_width=100,
            pixel_height=100,
            display_scale=1.0,
            image_format="png",
            image_base64=huge_b64,
        )


def test_remote_cloud_models_are_rejected():
    assert _is_remote_ollama_model({"name": "gemma4:31b-cloud"}) is True
    assert _is_remote_ollama_model({"name": "qwen2.5vl:3b", "remote_host": "https://ollama.com"}) is True
    assert _is_remote_ollama_model({"name": "qwen2.5vl:3b"}) is False

    provider = OllamaLocalProvider(model="gemma4:31b-cloud")
    resp = provider.ask_screen("What is visible?", "Finder", ["Desktop"], image_base64=VALID_PNG_B64)
    # Must fall back to local offline provider, never call remote :cloud
    assert resp.is_local is True
    assert resp.image_analyzed is False


def test_offline_fallback_never_claims_image_analyzed():
    resp = OfflineEvidenceProvider().ask_screen("Where is Save?", "TextEdit", ["Save", "Cancel"], image_base64=VALID_PNG_B64)
    assert resp.image_analyzed is False
    assert resp.grounding_mode == "ocr_grounded"


async def test_capture_to_vlm_integration_delivers_image_bytes():
    received_images: list[str] = []

    class MockImageVLM:
        def ask_screen(self, question, app_name, ocr_texts, ax_labels=None, image_base64=None):
            if image_base64:
                received_images.append(image_base64)
            return VLMResponse(
                answer=f"Analyzed {app_name} screenshot for: {question}",
                provider="mock_vlm",
                model="mock-vision-v1",
                grounding_mode="combined_evidence",
                image_analyzed=bool(image_base64),
                is_local=True,
                uncertain=False,
                evidence_count=1 + len(ocr_texts),
            )

    with tempfile.TemporaryDirectory(dir="/tmp", prefix="fs-vlm-") as d:
        sock_path = Path(d) / "t.sock"
        token = "test-session-token-0123456789abcdef"
        server = FlowsightIPCServer(socket_path=sock_path, auth_token=token)
        server._vlm = MockImageVLM()
        await server.start()
        try:
            async def send(msg_type: str, payload: dict):
                reader, writer = await asyncio.open_unix_connection(str(sock_path))
                env = {
                    "schema_version": SCHEMA_VERSION,
                    "request_id": f"req-{msg_type}",
                    "session_id": "sess-1",
                    "message_type": msg_type,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "auth_token": token,
                    "payload": payload,
                }
                writer.write((json.dumps(env) + "\n").encode("utf-8"))
                await writer.drain()
                raw = await reader.readline()
                writer.close()
                await writer.wait_closed()
                return json.loads(raw.decode("utf-8"))

            cap = await send("capture_frame", {
                "frame_id": "frame-vlm-1",
                "app_name": "Safari",
                "window_title": "Docs",
                "display_id": 1,
                "pixel_width": 1440,
                "pixel_height": 900,
                "display_scale": 2.0,
                "bounds": {"x": 0, "y": 0, "width": 1440, "height": 900, "coordinate_space": "display_points"},
                "captured_at": datetime.now(timezone.utc).isoformat(),
                "image_format": "png",
                "image_base64": VALID_PNG_B64,
            })
            assert cap["status"] == "ok"

            ask = await send("ask_screen", {
                "question": "What is on screen?",
                "app_name": "Safari",
                "frame_id": "frame-vlm-1",
                "ocr_texts": ["Docs"],
            })
            assert ask["status"] == "ok"
            assert ask["payload"]["image_analyzed"] is True
            assert ask["payload"]["grounding_mode"] == "combined_evidence"
            assert received_images == [VALID_PNG_B64]
            # Confirm no screenshot file persisted in socket dir
            assert [p.name for p in Path(d).iterdir()] == ["t.sock"]
        finally:
            await server.stop()
