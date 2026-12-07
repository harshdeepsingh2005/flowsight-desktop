# IPC Security Hardening (Phase H)

- **Transport & Permissions:** Local Unix domain socket with `0600` owner-only permissions.
- **Active Socket Protection:** On startup, `FlowsightIPCServer.start()` probes any existing socket before unlinking and refuses to take over a live engine's socket.
- **Authentication & Session Binding:** Constant-time `hmac.compare_digest` bearer token check + binding to the active `session_id` (`session_mismatch` on cross-session attempts).
- **Replay Protection:** Tracks seen `request_id`s (`duplicate_request_id` on replay).
- **Payload & Depth Limits:** Enforces `MAX_IPC_MESSAGE_BYTES = 16 MiB` and `MAX_JSON_DEPTH = 32`.
- **Log Redaction:** `redact_payload()` masks `auth_token`, `image_base64`, `password`, `token`, and `secret`.
