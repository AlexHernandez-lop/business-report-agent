"""
Robust JSON parsing for LLM-generated responses.

Real problem that motivated this module: when Claude is asked to return
SQL inside a JSON field, it sometimes formats it with real line breaks
(multi-line, "pretty") instead of a single line. A literal line break
inside a JSON string is invalid per spec and breaks json.loads() with
"Unterminated string" — even though the content is semantically correct.

Recovery strategy, in order:
1. Strip code fences (```json ... ```).
2. Extract the first balanced {...} block (in case the model added
   explanatory text before/after despite instructions).
3. Try strict json.loads().
4. If that fails, retry with strict=False (allows literal control
   characters inside strings — fixes the multi-line SQL case).
5. If that still fails, normalize literal line breaks inside strings
   to spaces as a last resort.

If everything fails, raises JSONParseError with the raw text for debugging.
"""

import json
import re


class JSONParseError(Exception):
    def __init__(self, raw_text: str, original_error: Exception):
        self.raw_text = raw_text
        self.original_error = original_error
        super().__init__(f"Could not parse JSON: {original_error}\nRaw text: {raw_text[:300]}")


def _extract_json_block(text: str) -> str:
    text = text.strip()
    text = re.sub(r"^```(json)?", "", text.strip())
    text = re.sub(r"```$", "", text.strip())
    text = text.strip()

    # If there's text before/after the JSON, extract the first balanced {...} block
    start = text.find("{")
    if start == -1:
        return text
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[start : i + 1]
    return text[start:]  # unbalanced, return whatever is there


def parse_json_response(raw_text: str) -> dict:
    candidate = _extract_json_block(raw_text)

    try:
        return json.loads(candidate)
    except json.JSONDecodeError:
        pass

    try:
        # strict=False allows control characters (literal line breaks)
        # inside strings — fixes the typical multi-line SQL case
        return json.loads(candidate, strict=False)
    except json.JSONDecodeError:
        pass

    try:
        # last resort: collapse literal line breaks into spaces
        normalized = candidate.replace("\n", " ").replace("\r", " ")
        return json.loads(normalized)
    except json.JSONDecodeError as e:
        raise JSONParseError(raw_text, e)
