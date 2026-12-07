"""Allowlisted typed tool registry with path-traversal and symlink-escape guards."""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any, Callable


class RiskTier(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ToolExecutionError(Exception):
    """Raised when a tool call is rejected or fails safely."""


@dataclass(frozen=True)
class ToolSpec:
    name: str
    version: str
    risk: RiskTier
    reversible: bool
    idempotent: bool
    timeout_s: float
    external_side_effect: bool
    requires_approval: bool
    description: str


def validate_sandbox_root(candidate_root: Path, approved_roots: list[Path]) -> Path:
    """Ensure candidate_root is inside one of the server-approved sandbox roots."""
    resolved = candidate_root.resolve()
    for root in approved_roots:
        if resolved.is_relative_to(root.resolve()):
            return resolved
    raise ToolExecutionError(f"Sandbox root not approved: {candidate_root}")


def resolve_sandboxed_path(raw_path: str, sandbox_root: Path) -> Path:
    """Resolve a path strictly inside sandbox_root, blocking traversal and symlink escapes."""
    if not raw_path or "\x00" in raw_path:
        raise ToolExecutionError("Invalid path.")
    root = sandbox_root.resolve()
    candidate = Path(raw_path)
    if not candidate.is_absolute():
        candidate = root / candidate
    # Check intermediate symlink components before final resolution
    cur = root
    if candidate.is_relative_to(root):
        for part in candidate.relative_to(root).parts:
            cur = cur / part
            if cur.is_symlink() and not cur.resolve().is_relative_to(root):
                raise ToolExecutionError(f"Symlink escape blocked: {raw_path}")
    resolved = candidate.resolve()
    if not resolved.is_relative_to(root):
        raise ToolExecutionError(f"Path escapes sandbox root: {raw_path}")
    return resolved


class ToolRegistry:
    """Allowlisted registry of typed tools. Never allows shell or arbitrary code execution."""

    def __init__(self, sandbox_root: Path) -> None:
        self.sandbox_root = sandbox_root.resolve()
        self._specs: dict[str, ToolSpec] = {}
        self._handlers: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] = {}
        self._register_defaults()

    def _register(
        self,
        spec: ToolSpec,
        handler: Callable[[dict[str, Any]], dict[str, Any]],
    ) -> None:
        if spec.risk == RiskTier.CRITICAL:
            raise ToolExecutionError(f"Critical capability '{spec.name}' is blocked from MVP.")
        self._specs[spec.name] = spec
        self._handlers[spec.name] = handler

    def get_spec(self, name: str) -> ToolSpec:
        if name not in self._specs:
            raise ToolExecutionError(f"Unknown or disallowed tool: {name}")
        return self._specs[name]

    def list_tools(self) -> list[ToolSpec]:
        return list(self._specs.values())

    def execute(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        _ = self.get_spec(name)
        return self._handlers[name](arguments)

    def _register_defaults(self) -> None:
        self._register(
            ToolSpec(
                name="list_selected_directory",
                version="1.0",
                risk=RiskTier.LOW,
                reversible=True,
                idempotent=True,
                timeout_s=5.0,
                external_side_effect=False,
                requires_approval=False,
                description="List entries in a directory within the selected sandbox.",
            ),
            self._list_directory,
        )
        self._register(
            ToolSpec(
                name="read_selected_file",
                version="1.0",
                risk=RiskTier.LOW,
                reversible=True,
                idempotent=True,
                timeout_s=5.0,
                external_side_effect=False,
                requires_approval=False,
                description="Read a bounded UTF-8 text file within the selected sandbox.",
            ),
            self._read_file,
        )
        self._register(
            ToolSpec(
                name="create_folder",
                version="1.0",
                risk=RiskTier.MEDIUM,
                reversible=True,
                idempotent=True,
                timeout_s=5.0,
                external_side_effect=False,
                requires_approval=True,
                description="Create a folder within the selected sandbox.",
            ),
            self._create_folder,
        )
        self._register(
            ToolSpec(
                name="move_file",
                version="1.0",
                risk=RiskTier.MEDIUM,
                reversible=True,
                idempotent=False,
                timeout_s=10.0,
                external_side_effect=False,
                requires_approval=True,
                description="Move a file within the selected sandbox.",
            ),
            self._move_file,
        )
        self._register(
            ToolSpec(
                name="rename_file",
                version="1.0",
                risk=RiskTier.MEDIUM,
                reversible=True,
                idempotent=False,
                timeout_s=5.0,
                external_side_effect=False,
                requires_approval=True,
                description="Rename a file or folder within the selected sandbox.",
            ),
            self._rename_file,
        )
        self._register(
            ToolSpec(
                name="delete_file",
                version="1.0",
                risk=RiskTier.HIGH,
                reversible=False,
                idempotent=False,
                timeout_s=5.0,
                external_side_effect=False,
                requires_approval=True,
                description="Permanently delete a file within the selected sandbox (high risk).",
            ),
            self._delete_file,
        )

    def _list_directory(self, args: dict[str, Any]) -> dict[str, Any]:
        target = resolve_sandboxed_path(str(args.get("path", ".")), self.sandbox_root)
        if not target.is_dir():
            raise ToolExecutionError(f"Not a directory: {target.name}")
        entries = sorted(p.name for p in target.iterdir())
        return {"path": str(target), "entries": entries}

    def _read_file(self, args: dict[str, Any]) -> dict[str, Any]:
        target = resolve_sandboxed_path(str(args["path"]), self.sandbox_root)
        if not target.is_file():
            raise ToolExecutionError(f"Not a file: {target.name}")
        content = target.read_text(encoding="utf-8")[:65536]
        return {"path": str(target), "content": content}

    def _create_folder(self, args: dict[str, Any]) -> dict[str, Any]:
        target = resolve_sandboxed_path(str(args["path"]), self.sandbox_root)
        target.mkdir(parents=True, exist_ok=True)
        return {"created": str(target)}

    def _move_file(self, args: dict[str, Any]) -> dict[str, Any]:
        src = resolve_sandboxed_path(str(args["source"]), self.sandbox_root)
        dst = resolve_sandboxed_path(str(args["destination"]), self.sandbox_root)
        overwrite = bool(args.get("overwrite", False))
        if not src.exists():
            raise ToolExecutionError(f"Source does not exist: {src.name}")
        if dst.exists() and not overwrite:
            raise ToolExecutionError(f"Destination already exists (no-clobber): {dst.name}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        # Revalidate immediately before filesystem write (TOCTOU mitigation)
        src = resolve_sandboxed_path(str(args["source"]), self.sandbox_root)
        dst = resolve_sandboxed_path(str(args["destination"]), self.sandbox_root)
        shutil.move(str(src), str(dst))
        return {"moved_from": str(src), "moved_to": str(dst)}

    def _rename_file(self, args: dict[str, Any]) -> dict[str, Any]:
        src = resolve_sandboxed_path(str(args["source"]), self.sandbox_root)
        dst = resolve_sandboxed_path(str(args["destination"]), self.sandbox_root)
        overwrite = bool(args.get("overwrite", False))
        if not src.exists():
            raise ToolExecutionError(f"Source does not exist: {src.name}")
        if dst.exists() and not overwrite:
            raise ToolExecutionError(f"Destination already exists (no-clobber): {dst.name}")
        src = resolve_sandboxed_path(str(args["source"]), self.sandbox_root)
        dst = resolve_sandboxed_path(str(args["destination"]), self.sandbox_root)
        if overwrite:
            src.replace(dst)
        else:
            src.rename(dst)
        return {"renamed_from": str(src), "renamed_to": str(dst)}

    def _delete_file(self, args: dict[str, Any]) -> dict[str, Any]:
        target = resolve_sandboxed_path(str(args["path"]), self.sandbox_root)
        if not target.is_file():
            raise ToolExecutionError(f"Target is not a file: {target.name}")
        target.unlink()
        return {"deleted": str(target)}
