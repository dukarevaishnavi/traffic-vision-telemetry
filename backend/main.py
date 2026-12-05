import asyncio
import os
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
import psycopg2
from psycopg2.extras import RealDictCursor

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"
load_dotenv(dotenv_path=ENV_PATH, override=True)

DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME", "vehicle_analytics")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD", "vaish8485")

TABLE_NAME = os.getenv("DB_TABLE", "vehicle_events")

app = FastAPI(title="Vehicle Analytics & Live Vision API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_conn():
    return psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD,
        connect_timeout=5,
    )


def get_table_columns(conn, table_name: str = TABLE_NAME) -> set:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT column_name
            FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = %s
            """,
            (table_name,),
        )
        return {row[0] for row in cur.fetchall()}


def build_where_clause(
    cols: set,
    date_str: Optional[str] = None,
    source_label: Optional[str] = None,
    vehicle_type: Optional[str] = None,
    direction: Optional[str] = None,
):
    clauses = []
    params = []

    if date_str and "timestamp" in cols:
        clauses.append("DATE(timestamp) = %s")
        params.append(date_str)
    elif date_str and "created_at" in cols:
        clauses.append("DATE(created_at) = %s")
        params.append(date_str)

    if source_label and source_label != "ALL" and "source_label" in cols:
        clauses.append("source_label = %s")
        params.append(source_label)

    if vehicle_type and vehicle_type != "ALL":
        for col_name in ("vehicle_type", "type", "class_name", "label"):
            if col_name in cols:
                clauses.append(f"LOWER({col_name}) = LOWER(%s)")
                params.append(vehicle_type)
                break

    if direction and direction != "ALL":
        for col_name in ("direction", "dir"):
            if col_name in cols:
                clauses.append(f"UPPER({col_name}) = UPPER(%s)")
                params.append(direction)
                break

    where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    return where_sql, params


@app.get("/")
def root():
    return {"status": "ok", "message": "Vehicle Analytics API running"}


@app.get("/api/summary")
def get_summary(
    date: Optional[str] = Query(default=None),
    source_label: Optional[str] = Query(default=None),
    vehicle_type: Optional[str] = Query(default=None),
    direction: Optional[str] = Query(default=None),
):
    try:
        with get_conn() as conn:
            cols = get_table_columns(conn, TABLE_NAME)
            if not cols:
                return {
                    "total_events": 0,
                    "total_in": 0,
                    "total_out": 0,
                    "total_challans": 0,
                    "by_type": [],
                    "by_color": [],
                }

            where_sql, params = build_where_clause(
                cols, date, source_label, vehicle_type, direction
            )

            dir_col = "direction" if "direction" in cols else ("dir" if "dir" in cols else None)
            type_col = next(
                (c for c in ("vehicle_type", "type", "class_name", "label") if c in cols),
                None,
            )
            color_col = next((c for c in ("color", "vehicle_color") if c in cols), None)
            challan_col = next(
                (c for c in ("challan", "is_challan", "violation") if c in cols),
                None,
            )

            in_expr = (
                f"COUNT(*) FILTER (WHERE UPPER({dir_col}) = 'IN')"
                if dir_col
                else "0"
            )
            out_expr = (
                f"COUNT(*) FILTER (WHERE UPPER({dir_col}) = 'OUT')"
                if dir_col
                else "0"
            )
            challan_expr = (
                f"COUNT(*) FILTER (WHERE {challan_col} IS TRUE OR UPPER(CAST({challan_col} AS TEXT)) IN ('TRUE', '1', 'YES', 'CHALLAN'))"
                if challan_col
                else "0"
            )

            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    f"""
                    SELECT
                        COUNT(*) AS total_events,
                        {in_expr} AS total_in,
                        {out_expr} AS total_out,
                        {challan_expr} AS total_challans
                    FROM {TABLE_NAME}
                    {where_sql}
                    """,
                    params,
                )
                counts = cur.fetchone() or {}

                by_type = []
                if type_col:
                    cur.execute(
                        f"""
                        SELECT COALESCE({type_col}, 'unknown') AS name, COUNT(*) AS count
                        FROM {TABLE_NAME}
                        {where_sql}
                        GROUP BY 1
                        ORDER BY count DESC
                        """,
                        params,
                    )
                    by_type = cur.fetchall()

                by_color = []
                if color_col:
                    cur.execute(
                        f"""
                        SELECT COALESCE({color_col}, 'unknown') AS name, COUNT(*) AS count
                        FROM {TABLE_NAME}
                        {where_sql}
                        GROUP BY 1
                        ORDER BY count DESC
                        """,
                        params,
                    )
                    by_color = cur.fetchall()

            return {
                "total_events": int(counts.get("total_events") or 0),
                "total_in": int(counts.get("total_in") or 0),
                "total_out": int(counts.get("total_out") or 0),
                "total_challans": int(counts.get("total_challans") or 0),
                "by_type": by_type,
                "by_color": by_color,
            }
    except Exception as exc:
        print("Error in /api/summary:", exc)
        return JSONResponse(
            status_code=500,
            content={"detail": f"Database error in /api/summary: {exc}"},
        )


@app.get("/api/sources")
def get_sources():
    try:
        with get_conn() as conn:
            cols = get_table_columns(conn, TABLE_NAME)
            if "source_label" not in cols:
                return {"sources": []}

            order_col = (
                "MAX(timestamp)"
                if "timestamp" in cols
                else ("MAX(created_at)" if "created_at" in cols else "MAX(id)" if "id" in cols else "source_label")
            )

            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    f"""
                    SELECT
                        source_label,
                        COUNT(*) AS event_count
                    FROM {TABLE_NAME}
                    WHERE source_label IS NOT NULL AND TRIM(source_label) <> ''
                    GROUP BY source_label
                    ORDER BY {order_col} DESC
                    """
                )
                rows = cur.fetchall()

            return {"sources": rows}
    except Exception as exc:
        print("Error in /api/sources:", exc)
        return JSONResponse(
            status_code=500,
            content={"detail": f"Database error in /api/sources: {exc}"},
        )


@app.get("/api/events")
def get_events(
    limit: int = Query(default=25, ge=1, le=500),
    date: Optional[str] = Query(default=None),
    source_label: Optional[str] = Query(default=None),
    vehicle_type: Optional[str] = Query(default=None),
    direction: Optional[str] = Query(default=None),
):
    try:
        with get_conn() as conn:
            cols = get_table_columns(conn, TABLE_NAME)
            if not cols:
                return {"events": []}

            where_sql, params = build_where_clause(
                cols, date, source_label, vehicle_type, direction
            )

            order_sql = (
                "ORDER BY timestamp DESC"
                if "timestamp" in cols
                else ("ORDER BY created_at DESC" if "created_at" in cols else ("ORDER BY id DESC" if "id" in cols else ""))
            )

            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    f"""
                    SELECT *
                    FROM {TABLE_NAME}
                    {where_sql}
                    {order_sql}
                    LIMIT %s
                    """,
                    [*params, limit],
                )
                rows = cur.fetchall()

            normalized = []
            for r in rows:
                item = dict(r)
                if "vehicle_type" not in item:
                    item["vehicle_type"] = (
                        item.get("type") or item.get("class_name") or item.get("label") or "vehicle"
                    )
                if "direction" not in item:
                    item["direction"] = item.get("dir") or ""
                if "color" not in item:
                    item["color"] = item.get("vehicle_color") or "unknown"
                if "challan" not in item:
                    raw_ch = item.get("is_challan") or item.get("violation") or False
                    item["challan"] = bool(raw_ch)
                normalized.append(item)

            return {"events": normalized}
    except Exception as exc:
        print("Error in /api/events:", exc)
        return JSONResponse(
            status_code=500,
            content={"detail": f"Database error in /api/events: {exc}"},
        )


@app.get("/api/stream")
async def get_stream_status():
    frame_path = BASE_DIR / "pipeline" / "latest_frame.jpg"

    async def mjpeg_generator():
        while True:
            try:
                if frame_path.exists() and frame_path.stat().st_size > 0:
                    data = frame_path.read_bytes()
                    if data:
                        yield (
                            b"--frame\r\n"
                            b"Content-Type: image/jpeg\r\n"
                            b"\r\n"
                            + data
                            + b"\r\n"
                        )
            except OSError:
                pass
            await asyncio.sleep(0.15)

    return StreamingResponse(
        mjpeg_generator(),
        media_type="multipart/x-mixed-replace; boundary=frame",
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
            "Pragma": "no-cache",
        },
    )