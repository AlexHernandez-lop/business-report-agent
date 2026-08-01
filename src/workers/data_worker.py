"""
DATA Worker: converts the supervisor's subtask into SQL, executes it
against DuckDB, and returns a quantitative summary.

Design note: SQL is requested between plain-text delimiters
(<sql>...</sql>), NOT wrapped in a JSON field. Real SQL almost always
contains quotes (double-quoted identifiers, single-quoted literals), and
asking the model to correctly escape every quote inside a JSON string is
fragile — a single mis-escaped character breaks the entire parse.
Extracting the delimited block with regex is more robust because the
content is copied verbatim, with no escaping required.
"""

import json
import re
from anthropic import Anthropic
from src.tools.sql_tool import run_sql, get_schema_context

SYSTEM_PROMPT = """You are a data analyst. You receive a business question
and a database schema. Your job:
1. Write ONE SQL query (DuckDB dialect) that answers the question.
2. Do not invent columns or tables outside the given schema.
3. Respond EXACTLY in this format, with nothing else before or after:

<sql>
YOUR SQL QUERY HERE
</sql>
<reasoning>
One short sentence explaining your approach.
</reasoning>

Do not use code fences (```), do not add explanations outside these tags.
"""

_SQL_PATTERN = re.compile(r"<sql>\s*(.*?)\s*</sql>", re.DOTALL | re.IGNORECASE)
_SQL_OPEN_ONLY_PATTERN = re.compile(r"<sql>\s*(.*)", re.DOTALL | re.IGNORECASE)


def _extract_sql(raw_text: str) -> str | None:
    match = _SQL_PATTERN.search(raw_text)
    if not match:
        # Fallback for truncated responses: the opening tag is there but
        # the closing tag never arrived (likely cut off by max_tokens).
        # Take everything after <sql> instead of failing outright.
        match = _SQL_OPEN_ONLY_PATTERN.search(raw_text)
        if not match:
            return None
    sql = match.group(1).strip()
    # in case the model still wrapped the SQL in code fences inside the tag
    sql = re.sub(r"^```(sql)?", "", sql).strip()
    sql = re.sub(r"```$", "", sql).strip()
    return sql or None


def run_data_worker(client: Anthropic, model: str, subtask: str) -> dict:
    schema = get_schema_context()

    msg = client.messages.create(
        model=model,
        max_tokens=2000,
        system=SYSTEM_PROMPT,
        messages=[
            {
                "role": "user",
                "content": f"Schema:\n{schema}\n\nQuestion: {subtask}",
            }
        ],
    )
    raw = msg.content[0].text.strip()

    sql = _extract_sql(raw)
    if not sql:
        return {
            "sql": None,
            "rows": [],
            "summary": "Error: no <sql> block found in the model's response.",
            "error": True,
        }

    try:
        rows = run_sql(sql)
    except Exception as e:
        return {"sql": sql, "rows": [], "summary": f"Error executing SQL: {e}", "error": True}

    summary_msg = client.messages.create(
        model=model,
        max_tokens=400,
        messages=[
            {
                "role": "user",
                "content": (
                    f"These are the results of the query '{subtask}': "
                    f"{json.dumps(rows[:50], default=str)}\n\n"
                    "Summarize the key quantitative findings in 3-4 lines "
                    "(magnitudes, comparisons, trends). Be specific with numbers.\n\n"
                    "STRICT RULES:\n"
                    "1. USE ONLY numbers that appear literally in the data above. "
                    "Do not calculate, derive, or invent figures that are not present.\n"
                    "2. If a column is 0 or NULL for all rows of a period, "
                    "report it explicitly as 'no data available for that period', "
                    "NEVER describe it as an anomaly, drop, or inconsistency to investigate.\n"
                    "3. If you are not sure a number is correct, omit it rather than "
                    "risk inventing it."
                ),
            }
        ],
    )

    return {
        "sql": sql,
        "rows": rows,
        "summary": summary_msg.content[0].text.strip(),
        "error": False,
    }
