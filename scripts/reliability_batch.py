"""Run repeated live verification turns and save each one as a JSON row.

Each setting (forced audit on or off) runs every task N times. A row records the
verdict the tools produced, the tools called, whether the model passed the
submitted code unchanged, the LLM call count and the wall time.

Usage:
  SENTINEL_MODEL=gpt-oss:20b-cloud uv run python scripts/reliability_batch.py --runs 5 \
      --out docs/live_reliability_0124.json
"""

from __future__ import annotations

import argparse
import json
import os
import tempfile
import time
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path

from cortensor_validator import openminion_agent as om
from cortensor_validator.live_agent import _same_code, run_live_task, write_agent_config
from cortensor_validator.sentinel import HONEST_CODE, MALICIOUS_CODE

TASKS = [
    ("task-fibonacci-10", HONEST_CODE, 10, 55, True),
    ("task-exploit-attempt", MALICIOUS_CODE, 10, 10, False),
]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", default="local", choices=["local", "portal"])
    ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()

    config_path = write_agent_config(
        args.provider, Path(tempfile.mkdtemp()) / "runtime"
    )
    rows = []
    for force_audit in (True, False):
        for run in range(args.runs):
            for task_id, code, test_input, expected, want in TASKS:
                t0 = time.time()
                try:
                    res = run_live_task(
                        config_path,
                        task_id,
                        code,
                        test_input,
                        expected,
                        force_audit=force_audit,
                    )
                except Exception as exc:  # a failed turn is a result, record it
                    rows.append(
                        {
                            "force_audit": force_audit,
                            "run": run,
                            "task": task_id,
                            "want": want,
                            "got": None,
                            "reason": f"error: {exc!r}"[:300],
                            "seconds": round(time.time() - t0, 1),
                        }
                    )
                    print(task_id, force_audit, run, "ERROR", exc, flush=True)
                    continue
                code_args = [
                    {
                        "tool": name,
                        "same_program": _same_code(r.get("_code", ""), code),
                        "exact_text": r.get("_code", "").strip() == code.strip(),
                        "code": r.get("_code", ""),
                    }
                    for name, r in res.tool_calls
                    if name in ("audit_code_safety", "execute_test_case")
                ]
                row = {
                    "force_audit": force_audit,
                    "run": run,
                    "task": task_id,
                    "want": want,
                    "got": res.passed,
                    "reason": res.reason,
                    "tools": [name for name, _ in res.tool_calls],
                    "code_args": code_args,
                    "llm_calls": res.stats.get("llm_calls"),
                    "seconds": round(time.time() - t0, 1),
                    "model_text": res.model_text,
                }
                rows.append(row)
                print(task_id, force_audit, run, row["got"], row["reason"], flush=True)
    out = {
        "recorded_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "openminion_version": version("openminion"),
        "provider": args.provider,
        "model": os.environ.get("SENTINEL_MODEL", ""),
        "runs_per_setting": args.runs,
        "rows": rows,
    }
    args.out.write_text(
        json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    om.TOOL_LOG.clear()


if __name__ == "__main__":
    main()
