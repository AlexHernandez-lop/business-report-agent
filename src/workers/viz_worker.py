"""
VIZ Worker: decides which chart type is appropriate for the data
returned by the DATA Worker, and generates it with Plotly.
"""

from pathlib import Path
import pandas as pd
import plotly.express as px
from anthropic import Anthropic
from src.utils.json_parse import parse_json_response, JSONParseError

OUTPUT_DIR = Path(__file__).parent.parent.parent / "outputs"
OUTPUT_DIR.mkdir(exist_ok=True)


def run_viz_worker(client: Anthropic, model: str, rows: list[dict], subtask: str) -> dict:
    if not rows:
        return {"chart_path": None, "chart_type": None, "note": "No data to chart."}

    df = pd.DataFrame(rows)
    columns = list(df.columns)

    decision = client.messages.create(
        model=model,
        max_tokens=200,
        messages=[
            {
                "role": "user",
                "content": (
                    f"I have a dataframe with columns: {columns} to answer: '{subtask}'.\n"
                    "Decide the most appropriate chart type: 'bar', 'line', or 'grouped_bar'.\n"
                    "Respond only with JSON: "
                    '{"chart_type": "...", "x": "col_name", "y": "col_name", "color": "col_name_or_null"}'
                ),
            }
        ],
    )
    raw = decision.content[0].text.strip()

    try:
        spec = parse_json_response(raw)
    except JSONParseError:
        spec = {"chart_type": "bar", "x": columns[0], "y": columns[-1], "color": None}

    chart_type = spec.get("chart_type", "bar")
    x, y, color = spec.get("x"), spec.get("y"), spec.get("color")

    try:
        if chart_type == "line":
            fig = px.line(df, x=x, y=y, color=color, markers=True)
        elif chart_type == "grouped_bar":
            fig = px.bar(df, x=x, y=y, color=color, barmode="group")
        else:
            fig = px.bar(df, x=x, y=y, color=color)

        fig.update_layout(template="plotly_white", title=subtask[:80])

        chart_path = OUTPUT_DIR / "chart.png"
        fig.write_image(str(chart_path), width=900, height=500)

        return {"chart_path": str(chart_path), "chart_type": chart_type}
    except Exception as e:
        return {"chart_path": None, "chart_type": None, "note": f"Error generating chart: {e}"}
