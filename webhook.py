import json
import os
import sqlite3
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from fastapi import FastAPI, Header, HTTPException, Request

DB_PATH = "qualtrics.db"
# Optional: set QUALTRICS_WEBHOOK_SECRET in your environment to require a matching header
WEBHOOK_SECRET = os.getenv("QUALTRICS_WEBHOOK_SECRET")


def init_db() -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS surveys (
                response_id TEXT PRIMARY KEY,
                recorded_date TEXT,
                payload JSON
            )
            """
        )


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(lifespan=lifespan)


@app.post("/qualtrics-webhook")
async def receive_qualtrics(
    request: Request,
    x_webhook_secret: str | None = Header(default=None),
):
    if WEBHOOK_SECRET and x_webhook_secret != WEBHOOK_SECRET:
        raise HTTPException(status_code=401, detail="Invalid webhook secret")

    try:
        data = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON payload")

    # Pull standard fields if mapped in Qualtrics, otherwise generate safe fallbacks
    response_id = str(
        data.get("response_id")
        or data.get("ResponseID")
        or uuid.uuid4()
    )
    recorded_date = str(
        data.get("recorded_date")
        or data.get("RecordedDate")
        or datetime.now(timezone.utc).isoformat()
    )

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO surveys (response_id, recorded_date, payload)
            VALUES (?, ?, ?)
            """,
            (response_id, recorded_date, json.dumps(data)),
        )

    return {"status": "ok", "response_id": response_id}
