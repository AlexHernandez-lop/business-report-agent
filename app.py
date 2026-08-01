from fastapi import FastAPI
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv()

from src.graph import run_pipeline  # noqa: E402

app = FastAPI(title="Business Report Multi-Agent System")


class QueryRequest(BaseModel):
    query: str


@app.post("/report")
def generate_report(req: QueryRequest):
    state = run_pipeline(req.query)
    return {
        "report": state.get("final_report"),
        "confidence": state.get("confidence"),
        "sources": state.get("sources"),
        "chart_path": state.get("viz_result", {}).get("chart_path"),
        "trace": state.get("trace"),
    }


@app.get("/health")
def health():
    return {"status": "ok"}
