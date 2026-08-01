"""
The Supervisor has two responsibilities (two separate graph nodes):

1. PLAN: breaks down the user's question into subtasks for each worker.
2. SYNTHESIZE: once workers return results, arbitrates between them
   (they may disagree) and drafts the final executive report.

The most important design point: the supervisor must NOT force a
narrative when the data doesn't support one. If the DATA worker finds
a drop but the NEWS worker finds no external cause, the report must
say "cause not identified" instead of hallucinating one.
"""

from anthropic import Anthropic
from src.utils.json_parse import parse_json_response, JSONParseError

PLAN_SYSTEM_PROMPT = """You are the supervisor of a multi-agent business
intelligence system. You receive a business question and a database schema,
and must break the question down into subtasks for 3 specialized workers:
- "data": a clear quantitative question that can be answered with SQL over
  the sales database described below. Only ask for breakdowns and
  comparisons that the schema can actually support — do not request
  dimensions (e.g. customer segment, subcategory) that are not columns
  in the schema. Keep it focused: one or two comparisons, not many at once.
- "news": what qualitative external context to search for (can stay
  generic, it gets refined later using the "data" result).
- "viz": what should be visualized.

Respond ONLY with JSON (no code fences, no extra text):
{"data": "...", "news": "...", "viz": "..."}
"""

CONFIDENCE_SYSTEM_PROMPT = """You are an evidence quality assessor.
You receive findings from two workers (quantitative data and qualitative
external context) and must judge how well-supported any causal
explanation would be.

Rules for assigning confidence:
- HIGH (0.75-1.0): there is clear quantitative evidence AND SPECIFIC
  external context (not generic) that supports or usefully contradicts it.
- MEDIUM (0.4-0.74): there is clear quantitative evidence, but the
  external context is generic, tangential, or insufficient to confirm a cause.
- LOW (0.0-0.39): the data worker failed, or there is no usable
  quantitative or qualitative evidence.

Important: sources that only give national/generic trends when the
question is about a specific region or product count as "generic"
context, NOT strong support — don't raise the confidence just because
search returned results, only if those results are actually relevant.

Respond ONLY with JSON (no code fences, no extra text):
{"confidence": 0.0-1.0, "label": "high|medium|low", "reasoning": "1 short sentence"}
"""

SYNTHESIZE_SYSTEM_PROMPT = """You are the supervisor drafting the final
executive report. You receive findings from three workers (quantitative
data, qualitative context, and an already-generated chart) plus an
already-determined confidence assessment that you MUST use as-is — do
not contradict or recalculate it.

Strict rules:
1. If the data worker and the news worker CONTRADICT each other, or the
   news worker found nothing relevant, say so explicitly. Do NOT invent a cause.
2. Explicitly attribute each claim to the worker it came from
   ("according to sales data..." / "according to external sources...").
3. The confidence level (high/medium/low) you report in the text MUST
   match exactly the level you were given — do not change it.
4. Format: markdown, maximum 300 words, with a title and 3-4 short sections.
5. Do not use emojis anywhere in the report.
"""


def plan_subtasks(client: Anthropic, model: str, query: str, schema: str) -> dict:
    msg = client.messages.create(
        model=model,
        max_tokens=400,
        system=PLAN_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": f"Schema:\n{schema}\n\nQuestion: {query}"}],
    )
    raw = msg.content[0].text.strip()
    try:
        parsed = parse_json_response(raw)
        # validate it has the 3 expected keys; if any is missing, fall back
        if all(k in parsed for k in ("data", "news", "viz")):
            return parsed
        return {"data": query, "news": query, "viz": query}
    except JSONParseError:
        # conservative fallback if the model doesn't return valid JSON
        return {"data": query, "news": query, "viz": query}


def assess_confidence(client: Anthropic, model: str, data_result: dict, news_result: dict) -> dict:
    if data_result.get("error"):
        # Clear case: we don't need the LLM to know that without data
        # confidence is low. Saves an API call.
        return {
            "confidence": 0.15,
            "label": "low",
            "reasoning": "The data worker failed, there is no quantitative evidence.",
        }

    context = f"""
--- DATA Worker ---
Summary: {data_result.get('summary')}

--- NEWS Worker ---
Summary: {news_result.get('summary')}
Number of sources found: {len(news_result.get('findings', []))}
"""

    msg = client.messages.create(
        model=model,
        max_tokens=200,
        system=CONFIDENCE_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": context}],
    )
    raw = msg.content[0].text.strip()

    try:
        parsed = parse_json_response(raw)
        return {
            "confidence": float(parsed.get("confidence", 0.5)),
            "label": parsed.get("label", "medium"),
            "reasoning": parsed.get("reasoning", ""),
        }
    except (JSONParseError, TypeError, ValueError):
        # conservative fallback: if we can't parse the model's judgment,
        # assume medium confidence rather than defaulting to high.
        return {"confidence": 0.5, "label": "medium", "reasoning": "Could not assess automatically."}


def synthesize_report(
    client: Anthropic,
    model: str,
    query: str,
    data_result: dict,
    news_result: dict,
    viz_result: dict,
) -> dict:
    confidence_assessment = assess_confidence(client, model, data_result, news_result)

    context = f"""
Original question: {query}

--- DATA Worker ---
SQL executed: {data_result.get('sql')}
Summary: {data_result.get('summary')}

--- NEWS Worker ---
Search: {news_result.get('query')}
Summary: {news_result.get('summary')}
Sources: {[f["url"] for f in news_result.get("findings", [])]}

--- VIZ Worker ---
Chart generated: {viz_result.get('chart_path')} (type: {viz_result.get('chart_type')})

--- Already-determined confidence assessment (use it as-is) ---
Level: {confidence_assessment['label']}
Reason: {confidence_assessment['reasoning']}
"""

    msg = client.messages.create(
        model=model,
        max_tokens=800,
        system=SYNTHESIZE_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": context}],
    )

    report_text = msg.content[0].text.strip()
    sources = [f["url"] for f in news_result.get("findings", [])]

    return {
        "final_report": report_text,
        "sources": sources,
        "confidence": confidence_assessment["confidence"],
    }
