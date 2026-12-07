"""Structured planner for bounded sandbox operations (rejects unsupported goals)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from .agent import AgentStep
from .tools import RiskTier

_EXT_CATEGORIES = {
    ".txt": "Documents",
    ".md": "Documents",
    ".pdf": "Documents",
    ".docx": "Documents",
    ".csv": "Documents",
    ".png": "Images",
    ".jpg": "Images",
    ".jpeg": "Images",
    ".webp": "Images",
    ".py": "Code",
    ".swift": "Code",
    ".js": "Code",
    ".ts": "Code",
    ".json": "Code",
}

_UNSUPPORTED_KEYWORDS = (
    "bash",
    "shell",
    "terminal",
    "sudo",
    "rm -rf",
    "email",
    "send message",
    "tweet",
    "post",
    "purchase",
    "pay",
    "buy",
    "install",
    "curl",
    "python -c",
)


class PlanResult(BaseModel):
    status: Literal["ready", "needs_clarification", "unsupported"]
    steps: list[AgentStep] = Field(default_factory=list)
    message: str


def plan_sandbox_goal_structured(goal: str, sandbox_root: Path) -> PlanResult:
    """Translate a bounded user goal into typed steps, or ask/reject honestly."""
    text = goal.strip()
    lower = text.lower()
    root = sandbox_root.resolve()

    if not text:
        return PlanResult(status="needs_clarification", message="Please describe the task you want to perform.")

    if any(kw in lower for kw in _UNSUPPORTED_KEYWORDS):
        return PlanResult(
            status="unsupported",
            message="Unsupported or blocked capability (shell execution, external messaging, or payments are not permitted).",
        )

    # 1. Organize / sort files by extension
    if any(kw in lower for kw in ("organize", "sort", "clean up", "cleanup", "group")):
        files = sorted(p for p in root.iterdir() if p.is_file()) if root.exists() else []
        if not files:
            return PlanResult(
                status="ready",
                message="Sandbox has no loose files; listing directory.",
                steps=[
                    AgentStep(
                        description=f"List sandbox directory '{root.name}'",
                        tool_name="list_selected_directory",
                        arguments={"path": "."},
                        preconditions="Sandbox directory exists",
                        expected_outcome="Sandbox contents listed",
                        risk=RiskTier.LOW,
                        requires_approval=False,
                    )
                ],
            )
        steps: list[AgentStep] = []
        created_folders: set[str] = set()
        for f in files[:8]:
            folder = _EXT_CATEGORIES.get(f.suffix.lower(), "Other")
            if folder not in created_folders and not (root / folder).exists():
                created_folders.add(folder)
                steps.append(
                    AgentStep(
                        description=f"Create '{folder}' folder",
                        tool_name="create_folder",
                        arguments={"path": folder},
                        preconditions="Sandbox directory exists",
                        expected_outcome=f"Folder '{folder}' exists",
                    )
                )
            steps.append(
                AgentStep(
                    description=f"Move '{f.name}' into '{folder}/'",
                    tool_name="move_file",
                    arguments={"source": f.name, "destination": f"{folder}/{f.name}"},
                    preconditions=f"'{f.name}' exists in sandbox",
                    expected_outcome=f"'{folder}/{f.name}' exists and '{f.name}' is moved",
                )
            )
        return PlanResult(status="ready", message=f"Planned {len(steps)} sandbox organization step(s).", steps=steps[:10])

    # 2. Rename A to B
    if lower.startswith("rename"):
        m = re.match(r"^rename\s+([^\s]+)\s+to\s+([^\s]+)$", text, flags=re.IGNORECASE)
        if not m:
            return PlanResult(
                status="needs_clarification",
                message="Specify both source and target names: 'rename <source> to <destination>'.",
            )
        src, dst = m.group(1), m.group(2)
        return PlanResult(
            status="ready",
            message="Planned rename operation.",
            steps=[
                AgentStep(
                    description=f"Rename '{src}' to '{dst}'",
                    tool_name="rename_file",
                    arguments={"source": src, "destination": dst},
                    preconditions=f"'{src}' exists in sandbox",
                    expected_outcome=f"'{dst}' exists and '{src}' is removed",
                )
            ],
        )

    # 3. Move A to B
    if lower.startswith("move"):
        m = re.match(r"^move\s+([^\s]+)\s+to\s+([^\s]+)$", text, flags=re.IGNORECASE)
        if not m:
            return PlanResult(
                status="needs_clarification",
                message="Specify both source and destination: 'move <source> to <destination>'.",
            )
        src, dst = m.group(1), m.group(2)
        return PlanResult(
            status="ready",
            message="Planned move operation.",
            steps=[
                AgentStep(
                    description=f"Move '{src}' to '{dst}'",
                    tool_name="move_file",
                    arguments={"source": src, "destination": dst},
                    preconditions=f"'{src}' exists in sandbox",
                    expected_outcome=f"'{dst}' exists and '{src}' is removed",
                )
            ],
        )

    # 4. Delete A (High risk)
    if lower.startswith(("delete", "remove")):
        m = re.match(r"^(?:delete|remove)\s+([^\s]+)$", text, flags=re.IGNORECASE)
        if not m:
            return PlanResult(
                status="needs_clarification",
                message="Specify a single file to delete: 'delete <filename>'.",
            )
        target = m.group(1)
        return PlanResult(
            status="ready",
            message="Planned high-risk delete operation (requires explicit approval).",
            steps=[
                AgentStep(
                    description=f"Permanently delete '{target}'",
                    tool_name="delete_file",
                    arguments={"path": target},
                    preconditions=f"'{target}' exists in sandbox",
                    expected_outcome=f"'{target}' is deleted from sandbox",
                )
            ],
        )

    # 5. List files
    if any(kw in lower for kw in ("list", "show files", "ls")):
        return PlanResult(
            status="ready",
            message="Planned directory listing.",
            steps=[
                AgentStep(
                    description=f"List files in '{root.name}'",
                    tool_name="list_selected_directory",
                    arguments={"path": "."},
                    preconditions="Sandbox directory exists",
                    expected_outcome="Sandbox entries listed",
                )
            ],
        )

    # 6. Create folder <name>
    m = re.match(r"^(?:create\s+folder|mkdir|new\s+folder)\s+([^\s/]+)$", text, flags=re.IGNORECASE)
    if m:
        folder_name = m.group(1).strip()
        return PlanResult(
            status="ready",
            message=f"Planned folder creation '{folder_name}'.",
            steps=[
                AgentStep(
                    description=f"Create folder '{folder_name}' in sandbox",
                    tool_name="create_folder",
                    arguments={"path": folder_name},
                    preconditions="Sandbox directory exists",
                    expected_outcome=f"Folder '{folder_name}' exists in sandbox",
                )
            ],
        )

    return PlanResult(
        status="unsupported",
        message="Unsupported request. Try: 'organize files', 'create folder <name>', 'rename <a> to <b>', 'move <a> to <b>', 'delete <file>', or 'list files'.",
    )


def plan_sandbox_goal(goal: str, sandbox_root: Path) -> list[AgentStep]:
    """Compatibility wrapper returning steps list when ready, or empty list otherwise."""
    return plan_sandbox_goal_structured(goal, sandbox_root).steps
