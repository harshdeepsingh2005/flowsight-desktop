"""Run the 24-task DesktopTrace engineering pilot and save reproducible JSON output."""

from __future__ import annotations

import json
from pathlib import Path

from flowsight_engine.pilot import run_desktoptrace_pilot


def main() -> None:
    report = run_desktoptrace_pilot(seed=42)
    out_path = Path(__file__).resolve().parents[2] / "reports" / "pilot_report.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
