"""
Minimal eval harness for the multi-agent system.

Runs a fixed set of business questions and measures:
- Did a report get generated without errors?
- Was the hidden event found (LATAM-North, Q3 2025)? (keyword check)
- Confidence reported by the supervisor
- Number of steps executed (cost/latency proxy)

This is the portfolio-differentiating point: not just "it works", but
measurable evidence of how well it works and how to detect regressions.

Usage:
    python -m tests.eval_harness
"""

import time
import json
import sys
from pathlib import Path
from dotenv import load_dotenv

# Allows running as both `python -m tests.eval_harness` (recommended)
# and `python tests/eval_harness.py` directly — in the latter case,
# Python only adds the tests/ folder to the path, not the project root,
# so we add it manually here.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

load_dotenv()

from src.graph import run_pipeline  # noqa: E402

EVAL_SET = [
    {
        "id": "case_hidden_event",
        "query": "Why did industrial product sales drop in LATAM-North in Q3 2025?",
        "expect_keywords": ["latam-north", "q3", "2025", "industrial"],
    },
    {
        "id": "case_general_trend",
        "query": "How has total revenue by region evolved over the last two years?",
        "expect_keywords": ["region", "revenue"],
    },
    {
        "id": "case_no_anomaly",
        "query": "Was there any relevant change in Consumer-B sales in US-West in 2024?",
        "expect_keywords": ["consumer-b", "us-west"],
    },
]


def score_case(case: dict) -> dict:
    start = time.time()
    try:
        state = run_pipeline(case["query"])
        data_result = state.get("data_result", {}) or {}
        error = data_result.get("error", False)
    except Exception as e:
        return {
            "id": case["id"],
            "success": False,
            "error": str(e),
            "latency_sec": time.time() - start,
        }

    elapsed = time.time() - start
    report = (state.get("final_report") or "").lower()

    keyword_hits = sum(1 for kw in case["expect_keywords"] if kw.lower() in report)
    keyword_coverage = keyword_hits / len(case["expect_keywords"])

    result = {
        "id": case["id"],
        "success": not error,
        "confidence": state.get("confidence"),
        "keyword_coverage": round(keyword_coverage, 2),
        "num_steps": len(state.get("trace", [])),
        "latency_sec": round(elapsed, 2),
    }

    # If the DATA worker failed, save the generated SQL and error message
    # so the case can be debugged without having to rerun it (each run
    # costs real API calls).
    if error:
        result["debug_sql"] = data_result.get("sql")
        result["debug_error_summary"] = data_result.get("summary")

    return result


def main():
    results = [score_case(c) for c in EVAL_SET]

    success_rate = sum(r["success"] for r in results) / len(results)
    avg_confidence = sum(r.get("confidence") or 0 for r in results) / len(results)
    avg_keyword_cov = sum(r.get("keyword_coverage") or 0 for r in results) / len(results)
    avg_latency = sum(r.get("latency_sec") or 0 for r in results) / len(results)

    summary = {
        "success_rate": round(success_rate, 2),
        "avg_confidence": round(avg_confidence, 2),
        "avg_keyword_coverage": round(avg_keyword_cov, 2),
        "avg_latency_sec": round(avg_latency, 2),
        "cases": results,
    }

    out_path = Path(__file__).parent / "eval_results.json"
    out_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print(f"\nResults saved to {out_path}")


if __name__ == "__main__":
    main()
