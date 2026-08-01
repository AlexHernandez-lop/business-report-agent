"""
NEWS/CONTEXT Worker: searches for qualitative context (news, events)
that might explain a quantitative finding from the DATA Worker.
"""

import re
from anthropic import Anthropic
from src.tools.search_tool import web_search


def run_news_worker(client: Anthropic, model: str, subtask: str, data_summary: str = "") -> dict:
    # The news worker receives the data worker's summary (if it already ran)
    # so it can formulate a more precise search — this is communication
    # between workers via the supervisor, not direct coupling.
    query_gen = client.messages.create(
        model=model,
        max_tokens=200,
        messages=[
            {
                "role": "user",
                "content": (
                    f"Business question: {subtask}\n"
                    f"Quantitative finding (if any): {data_summary}\n\n"
                    "Generate ONE short web search query (5-8 words) in English, "
                    "the one most likely to return real results, to find "
                    "context/news that could explain this finding. Reply with only the query."
                ),
            }
        ],
    )
    raw_query = query_gen.content[0].text.strip()
    # Strips markdown (bold/italics) and quotes the model sometimes adds
    # decoratively, since they leak literally into the search.
    search_query = re.sub(r"[*_]+", "", raw_query).strip().strip('"').strip("'").strip()

    results = web_search(search_query, max_results=5)

    if not results:
        return {
            "query": search_query,
            "findings": [],
            "summary": "No relevant results found in the web search.",
        }

    synth = client.messages.create(
        model=model,
        max_tokens=400,
        messages=[
            {
                "role": "user",
                "content": (
                    f"Search results for '{search_query}':\n\n"
                    + "\n".join(f"- {r['title']}: {r['snippet']}" for r in results)
                    + "\n\nSummarize in 2-3 lines whether these results offer plausible "
                    "context for the business finding. If there is NO clear connection, "
                    "say so explicitly instead of forcing one."
                ),
            }
        ],
    )

    return {
        "query": search_query,
        "findings": results,
        "summary": synth.content[0].text.strip(),
    }
