import os
import psycopg
from fastapi import FastAPI, HTTPException

app = FastAPI(title="FinOps RPG Agent", version="0.1.0")

DATABASE_URL = os.getenv("DATABASE_URL")


@app.get("/health")
def health_check():
    try:
        with psycopg.connect(DATABASE_URL) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1;")
                cur.fetchone()
        return {"status": "ok", "database": "connected"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"DB error: {str(e)}")