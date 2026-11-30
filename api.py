from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from ask import answer, MODEL

app = FastAPI(title="Text-to-SQL Assistant", version="1.0")


class AskRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=300)


class AskResponse(BaseModel):
    status: str                      # ok | cannot_answer | blocked | error
    sql: str | None = None
    columns: list[str] | None = None
    rows: list[list] | None = None
    truncated: bool = False
    message: str | None = None
    attempts: int


@app.get("/health")
def health():
    return {"status": "ok", "model": MODEL}


@app.post("/ask", response_model=AskResponse)
def ask(req: AskRequest):
    try:
        res = answer(req.question)
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))
    return AskResponse(
        status=res["status"],
        sql=res["sql"],
        columns=res.get("columns"),
        rows=[list(r) for r in res["rows"]] if res["rows"] is not None else None,
        truncated=res.get("truncated", False),
        message=res["message"],
        attempts=res["attempts"],
    )