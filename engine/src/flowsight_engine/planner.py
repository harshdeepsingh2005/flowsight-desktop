"""Deterministic natural-language planner for bounded sandbox file operations."""

from __future__ import annotations

import re
from pathlib import Path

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


def plan_sandbox_goal(goal: str, sandbox_root: Path) -> list[AgentStep]:
    """Translate a bounded user goal into typed, allowlisted AgentStep objects."""
    text = goal.strip()
    lower = text.lower()
    root = sandbox_root.resolve()

    # 1. Organize / sort files by extension
    if any(kw in lower for kw in ("organize", "sort", "clean up", "cleanup", "group")):
        files = sorted(p for p in root.iterdir() if p.is_file()) if root.exists() else []
        if not files:
            return [
                AgentStep(
                    description=f"List sandbox directory '{root.name}'",
                    tool_name="list_selected_directory",
                    arguments={"path": "."},
                    preconditions="Sandbox directory exists",
                    expected_outcome="Sandbox contents listed",
                    risk=RiskTier.LOW,
                    requires_approval=False,
                )
            ]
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
        return steps[:10]

    # 2. Rename A to B
    m = re.match(r"^rename\s+([^\s]+)\s+to\s+([^\s]+)$", text, flags=re.IGNORECASE)
    if m:
        src, dst = m.group(1), m.group(2)
        return [
            AgentStep(
                description=f"Rename '{src}' to '{dst}'",
                tool_name="rename_file",
                arguments={"source": src, "destination": dst},
                preconditions=f"'{src}' exists in sandbox",
                expected_outcome=f"'{dst}' exists and '{src}' is removed",
            )
        ]

    # 3. Move A to B
    m = re.match(r"^move\s+([^\s]+)\s+to\s+([^\s]+)$", text, flags=re.IGNORECASE)
    if m:
        src, dst = m.group(1), m.group(2)
        return [
            AgentStep(
                description=f"Move '{src}' to '{dst}'",
                tool_name="move_file",
                arguments={"source": src, "destination": dst},
                preconditions=f"'{src}' exists in sandbox",
                expected_outcome=f"'{dst}' exists and '{src}' is removed",
            )
        ]

    # 4. Delete A (High risk)
    m = re.match(r"^(?:delete|remove)\s+([^\s]+)$", text, flags=re.IGNORECASE)
    if m:
        target = m.group(1)
        return [
            AgentStep(
                description=f"Permanently delete '{target}'",
                tool_name="delete_file",
                arguments={"path": target},
                preconditions=f"'{target}' exists in sandbox",
                expected_outcome=f"'{target}' is deleted from sandbox",
            )
        ]

    # 5. List files
    if any(kw in lower for kw in ("list", "show files", "ls")):
        return [
            AgentStep(
                description=f"List files in '{root.name}'",
                tool_name="list_selected_directory",
                arguments={"path": "."},
                preconditions="Sandbox directory exists",
                expected_outcome="Sandbox entries listed",
            )
        ]

    # 6. Create folder <name> (or bare folder name)
    m = re.match(r"^(?:create\s+folder|mkdir|new\s+folder)\s+(.+)$", text, flags=re.IGNORECASE)
    folder_name = (m.group(1) if m else text).strip().replace("/", "_")
    return [
        AgentStep(
            description=f"Create folder '{folder_name}' in sandbox",
            tool_name="create_folder",
            arguments={"path": folder_name},
            preconditions="Sandbox directory exists",
            expected_outcome=f"Folder '{folder_name}' exists in sandbox",
        )
    ]
