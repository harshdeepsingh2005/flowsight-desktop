"""Tests for authenticated local IPC server and schemas."""

from __future__ import annotations

import asyncio
import base64
import json
import stat
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pytest

from flowsight_engine.ipc_schema import SCHEMA_VERSION
from flowsight_engine.server import FlowsightIPCServer


@pytest.fixture
async def ipc_server():
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="fs-") as short_dir:
        sock_dir = Path(short_dir)
        sock_path = sock_dir / "t.sock"
        token = "test-session-token-0123456789abcdef"
        server = FlowsightIPCServer(socket_path=sock_path, auth_token=token, max_message_bytes=4096)
        await server.start()
        try:
            yield sock_path, token, sock_dir
        finally:
            await server.stop()


async def _send_raw(sock_path: Path, payload: dict | str) -> dict:
    reader, writer = await asyncio.open_unix_connection(str(sock_path))
    try:
        line = payload if isinstance(payload, str) else json.dumps(payload)
        writer.write((line + "\n").encode("utf-8"))
        await writer.drain()
        raw = await reader.readline()
        return json.loads(raw.decode("utf-8"))
    finally:
        writer.close()
        await writer.wait_closed()


def _base_envelope(token: str, message_type: str, payload: dict | None = None) -> dict:
    return {
        "schema_version": SCHEMA_VERSION,
        "request_id": "req-1",
        "session_id": "sess-1",
        "message_type": message_type,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "auth_token": token,
        "payload": payload or {},
    }


async def test_socket_permissions_are_owner_only(ipc_server):
    sock_path, _, _ = ipc_server
    mode = stat.S_IMODE(sock_path.stat().st_mode)
    assert mode == 0o600


async def test_ping_succeeds_with_valid_token(ipc_server):
    sock_path, token, _ = ipc_server
    resp = await _send_raw(sock_path, _base_envelope(token, "ping"))
    assert resp["status"] == "ok"
    assert resp["payload"]["pid"] > 0
    assert resp["payload"]["rss_mb"] > 0


async def test_invalid_token_is_rejected(ipc_server):
    sock_path, _, _ = ipc_server
    resp = await _send_raw(sock_path, _base_envelope("wrong-token-0123456789abcdef", "ping"))
    assert resp["status"] == "error"
    assert resp["error"] == "unauthorized"


async def test_unsupported_schema_version_is_rejected(ipc_server):
    sock_path, token, _ = ipc_server
    env = _base_envelope(token, "ping")
    env["schema_version"] = "99.0"
    resp = await _send_raw(sock_path, env)
    assert resp["status"] == "error"
    assert "unsupported_schema_version" in resp["error"]


async def test_oversized_message_is_rejected(ipc_server):
    sock_path, token, _ = ipc_server
    env = _base_envelope(token, "ping", {"padding": "x" * 10000})
    resp = await _send_raw(sock_path, env)
    assert resp["status"] == "error"
    assert resp["error"] == "message_too_large"


async def test_capture_frame_validates_coordinate_space_and_ephemeral_image(ipc_server):
    sock_path, token, sock_dir = ipc_server
    fake_png = base64.b64encode(b"\x89PNG\r\n\x1a\nfake").decode("ascii")
    frame_payload = {
        "frame_id": "frame-001",
        "app_name": "Finder",
        "window_title": "Documents",
        "window_id": 42,
        "display_id": 1,
        "pixel_width": 2560,
        "pixel_height": 1600,
        "display_scale": 2.0,
        "bounds": {
            "x": 0.0,
            "y": 0.0,
            "width": 1280.0,
            "height": 800.0,
            "coordinate_space": "display_points",
        },
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "image_format": "png",
        "image_base64": fake_png,
    }
    resp = await _send_raw(sock_path, _base_envelope(token, "capture_frame", frame_payload))
    assert resp["status"] == "ok"
    assert resp["payload"]["frame_id"] == "frame-001"
    assert resp["payload"]["coordinate_space"] == "display_points"
    assert resp["payload"]["received_image_bytes"] == len(b"\x89PNG\r\n\x1a\nfake")
    # Ensure no raw image files were written to disk
    assert [p.name for p in sock_dir.iterdir()] == ["t.sock"]
