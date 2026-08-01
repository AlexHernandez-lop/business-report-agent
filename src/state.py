"""
Shared graph state. Each worker READS what it needs and WRITES its own
result to its own key — the supervisor is the only one that reads the
full state to synthesize the final report.
"""

from typing import Optional, TypedDict


class AgentState(TypedDict, total=False):
    # --- input ---
    query: str  # the user's business question

    # --- supervisor's plan ---
    subtasks: dict  # {"data": "...", "news": "...", "viz": "..."} produced by the supervisor

    # --- each worker's results ---
    data_result: Optional[dict]      # {"sql": str, "rows": list, "summary": str}
    news_result: Optional[dict]      # {"query": str, "findings": list[dict], "summary": str}
    viz_result: Optional[dict]       # {"chart_path": str, "chart_type": str}

    # --- flow control ---
    confidence: Optional[float]      # supervisor's confidence in the final report (0-1)
    needs_clarification: bool        # True if the supervisor detected unresolved ambiguity

    # --- final output ---
    final_report: Optional[str]      # executive narrative in markdown
    sources: list                    # list of cited sources (for traceability)

    # --- observability ---
    trace: list  # log of executed steps, for debugging and the eval harness
