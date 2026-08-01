"""
Orchestration graph:

        START
          |
      [plan_node]  <- supervisor breaks down the question
          |
      [data_node]  <- DATA worker runs first (sequential)
          |
      [news_node]  <- NEWS worker uses DATA's summary to search more precisely
          |
      [viz_node]   <- VIZ worker uses DATA's rows
          |
   [synthesize_node] <- supervisor arbitrates and drafts the report
          |
         END

Design note: DATA -> NEWS is intentionally sequential (NEWS needs DATA's
summary to generate a more precise search), but VIZ could run in parallel
with NEWS since both only depend on DATA. Kept sequential here for
simplicity/readability; a v2 could parallelize NEWS and VIZ with
LangGraph's fan-out to reduce latency.
"""

import os
from anthropic import Anthropic
from langgraph.graph import StateGraph, END

from src.state import AgentState
from src.supervisor import plan_subtasks, synthesize_report
from src.tools.sql_tool import get_schema_context
from src.workers.data_worker import run_data_worker
from src.workers.news_worker import run_news_worker
from src.workers.viz_worker import run_viz_worker

MODEL = os.getenv("CLAUDE_MODEL", "claude-sonnet-4-6")


def _client() -> Anthropic:
    return Anthropic()  # reads ANTHROPIC_API_KEY from the environment


def plan_node(state: AgentState) -> AgentState:
    client = _client()
    schema = get_schema_context()
    subtasks = plan_subtasks(client, MODEL, state["query"], schema)
    trace = state.get("trace", [])
    trace.append({"step": "plan", "output": subtasks})
    return {"subtasks": subtasks, "trace": trace}


def data_node(state: AgentState) -> AgentState:
    client = _client()
    result = run_data_worker(client, MODEL, state["subtasks"]["data"])
    trace = state.get("trace", [])
    trace_entry = {"step": "data_worker", "sql": result.get("sql"), "error": result.get("error")}
    if result.get("error"):
        trace_entry["error_detail"] = (result.get("summary") or "")[:300]
    trace.append(trace_entry)
    return {"data_result": result, "trace": trace}


def news_node(state: AgentState) -> AgentState:
    client = _client()
    data_summary = state.get("data_result", {}).get("summary", "")
    result = run_news_worker(client, MODEL, state["subtasks"]["news"], data_summary)
    trace = state.get("trace", [])
    trace.append({"step": "news_worker", "query": result.get("query")})
    return {"news_result": result, "trace": trace}


def viz_node(state: AgentState) -> AgentState:
    client = _client()
    rows = state.get("data_result", {}).get("rows", [])
    result = run_viz_worker(client, MODEL, rows, state["subtasks"]["viz"])
    trace = state.get("trace", [])
    trace.append({"step": "viz_worker", "chart_type": result.get("chart_type")})
    return {"viz_result": result, "trace": trace}


def synthesize_node(state: AgentState) -> AgentState:
    client = _client()
    out = synthesize_report(
        client,
        MODEL,
        state["query"],
        state.get("data_result", {}),
        state.get("news_result", {}),
        state.get("viz_result", {}),
    )
    trace = state.get("trace", [])
    trace.append({"step": "synthesize", "confidence": out["confidence"]})
    return {
        "final_report": out["final_report"],
        "sources": out["sources"],
        "confidence": out["confidence"],
        "trace": trace,
    }


def build_graph():
    graph = StateGraph(AgentState)

    graph.add_node("plan", plan_node)
    graph.add_node("data", data_node)
    graph.add_node("news", news_node)
    graph.add_node("viz", viz_node)
    graph.add_node("synthesize", synthesize_node)

    graph.set_entry_point("plan")
    graph.add_edge("plan", "data")
    graph.add_edge("data", "news")
    graph.add_edge("news", "viz")
    graph.add_edge("viz", "synthesize")
    graph.add_edge("synthesize", END)

    return graph.compile()


def run_pipeline(query: str) -> AgentState:
    app = build_graph()
    initial_state: AgentState = {"query": query, "trace": []}
    final_state = app.invoke(initial_state)
    return final_state
