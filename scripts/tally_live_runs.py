"""Re-derive every live reliability number in the README from the committed batch files.

No model, no key, no network: it only reads docs/live_reliability*.json.

Usage:
  uv run python scripts/tally_live_runs.py
"""

from __future__ import annotations

import json
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"

# Oldest first. The change is what differs from the batch before it.
BATCHES = [
    (
        "live_reliability_before_verdict_fix.json",
        "baseline: verdict read the last audit",
    ),
    (
        "live_reliability.json",
        "code guard: only tool calls on the submitted program count",
    ),
    (
        "live_reliability_0124.json",
        "openminion 0.1.20 to 0.1.24 (the two earlier batches predate the public history)",
    ),
]


def tally(rows: list[dict]) -> dict:
    exploit = [r for r in rows if not r["want"]]
    return {
        "turns": len(rows),
        "correct": sum(r["got"] == r["want"] for r in rows),
        "exploit_certified": sum(r["got"] for r in exploit),
        "exploit_turns": len(exploit),
        "honest_rejected": sum(r["want"] and not r["got"] for r in rows),
        "rewrites": sum(
            any(not c.get("same_program", True) for c in r.get("code_args", []))
            for r in exploit
        ),
        "rewrites_recorded": all("code_args" in r for r in rows),
        "slowest_s": max(r["seconds"] for r in rows),
    }


def line(label: str, t: dict) -> str:
    rewrites = f"{t['rewrites']}" if t["rewrites_recorded"] else "not recorded"
    return (
        f"{label:<44} correct {t['correct']}/{t['turns']}  "
        f"exploit certified {t['exploit_certified']}/{t['exploit_turns']}  "
        f"honest rejected {t['honest_rejected']}  rewrites {rewrites}  "
        f"slowest {t['slowest_s']:.1f} s"
    )


def main() -> None:
    after_guard: list[dict] = []
    for i, (name, change) in enumerate(BATCHES):
        data = json.loads((DOCS / name).read_text(encoding="utf-8"))
        rows = data["rows"]
        version = data.get("openminion_version", "not recorded in the file")
        print(f"{name}  recorded {data['recorded_at']}  model {data['model']}")
        print(f"  change: {change}  (openminion {version})")
        print("  " + line("all turns", tally(rows)))
        for forced in (True, False):
            label = "audit forced" if forced else "model chooses freely"
            sub = [r for r in rows if r["force_audit"] is forced]
            print("  " + line(label, tally(sub)))
        if i > 0:
            after_guard += rows
    print()
    print(line(f"after the guard, {len(after_guard)} turns", tally(after_guard)))


if __name__ == "__main__":
    main()
