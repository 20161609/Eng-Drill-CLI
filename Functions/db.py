from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import List, Optional

@dataclass
class SessionRow:
    id: int
    started_at: str
    ended_at: str
    duration_sec: int
    category: str
    questions: int
    avg_score: float

@dataclass
class AggRow:
    bucket: str
    avg_score: float
    sessions: int
    questions: int
    duration_sec: int

def _normalize_dt(s: str) -> str:
    return s.replace("T", " ")

class DB:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(self.db_path)
        con.row_factory = sqlite3.Row
        return con

    def _init_db(self) -> None:
        with self._connect() as con:
            con.execute("PRAGMA journal_mode=WAL;")
            con.execute("PRAGMA foreign_keys=ON;")
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    started_at TEXT NOT NULL,
                    ended_at TEXT NOT NULL,
                    duration_sec INTEGER NOT NULL,
                    category TEXT NOT NULL,
                    questions INTEGER NOT NULL,
                    avg_score REAL NOT NULL
                );
                """
            )
            con.execute("CREATE INDEX IF NOT EXISTS idx_sessions_started_at ON sessions(started_at);")
            con.execute("CREATE INDEX IF NOT EXISTS idx_sessions_category ON sessions(category);")
            con.commit()

    def insert_session(
        self,
        started_at: str,
        ended_at: str,
        duration_sec: int,
        category: str,
        questions: int,
        avg_score: float
    ) -> int:
        started_at = _normalize_dt(started_at)
        ended_at = _normalize_dt(ended_at)
        with self._connect() as con:
            cur = con.execute(
                """
                INSERT INTO sessions (started_at, ended_at, duration_sec, category, questions, avg_score)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (started_at, ended_at, int(duration_sec), category, int(questions), float(avg_score)),
            )
            con.commit()
            return int(cur.lastrowid)

    def list_sessions(self, limit: int = 20) -> List[SessionRow]:
        limit = max(1, min(int(limit), 500))
        with self._connect() as con:
            rows = con.execute(
                """
                SELECT id, started_at, ended_at, duration_sec, category, questions, avg_score
                FROM sessions
                ORDER BY datetime(started_at) DESC, id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [
                SessionRow(
                    id=int(r["id"]),
                    started_at=str(r["started_at"]),
                    ended_at=str(r["ended_at"]),
                    duration_sec=int(r["duration_sec"]),
                    category=str(r["category"]),
                    questions=int(r["questions"]),
                    avg_score=float(r["avg_score"]),
                )
                for r in rows
            ]

    def count_sessions(self) -> int:
        with self._connect() as con:
            r = con.execute("SELECT COUNT(*) AS c FROM sessions").fetchone()
            return int(r["c"]) if r else 0

    def aggregate(self, mode: str, limit: int, offset: int = 0, category: Optional[str] = None) -> List[AggRow]:
        mode = mode.lower().strip()
        limit = max(1, min(int(limit), 500))
        offset = max(0, int(offset))

        if mode == "daily":
            bucket_expr = "date(started_at)"
        elif mode == "monthly":
            bucket_expr = "strftime('%Y-%m', started_at)"
        elif mode in {"annual", "yearly", "year"}:
            bucket_expr = "strftime('%Y', started_at)"
        else:
            raise ValueError("mode must be daily/monthly/annual")

        where = ""
        params: List[object] = []
        if category:
            where = "WHERE category = ?"
            params.append(category)

        sql = f"""
        SELECT
            {bucket_expr} AS bucket,
            AVG(avg_score) AS avg_score,
            COUNT(*) AS sessions,
            SUM(questions) AS questions,
            SUM(duration_sec) AS duration_sec
        FROM sessions
        {where}
        GROUP BY bucket
        ORDER BY bucket DESC
        LIMIT ? OFFSET ?
        """

        params.extend([limit, offset])

        with self._connect() as con:
            rows = con.execute(sql, params).fetchall()

        out: List[AggRow] = []
        for r in rows:
            b = str(r["bucket"])
            if b in {"None", "NULL"}:
                continue
            out.append(
                AggRow(
                    bucket=b,
                    avg_score=float(r["avg_score"] or 0.0),
                    sessions=int(r["sessions"] or 0),
                    questions=int(r["questions"] or 0),
                    duration_sec=int(r["duration_sec"] or 0),
                )
            )
        return out
