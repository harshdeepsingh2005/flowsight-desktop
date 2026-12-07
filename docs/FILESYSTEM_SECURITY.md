# Filesystem Security (Phase G)

- **Server-Side Approved Sandbox Roots:** `validate_sandbox_root()` enforces that `sandbox_root` falls inside server-configured `approved_sandbox_roots` (client IPC payloads cannot escape to `/` or `~`).
- **Traversal & Symlink Escape Prevention:** `resolve_sandboxed_path()` rejects NUL bytes, `..` traversal, and intermediate or final symlinks resolving outside `sandbox_root`.
- **No-Clobber by Default:** `move_file` and `rename_file` refuse to overwrite an existing destination unless `overwrite=True` is explicitly provided and approved.
- **TOCTOU Mitigation:** Paths are re-resolved immediately before filesystem mutation.
