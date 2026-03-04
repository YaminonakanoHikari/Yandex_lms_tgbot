import sqlite3
import json
from typing import List, Dict, Optional


class Database:
    def __init__(self, db_path: str = "db/tasks.db"):
        self.db_path = db_path
        self._init_db()

    def _conn(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        with self._conn() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY,
                    username TEXT NOT NULL,
                    created_at TEXT DEFAULT (datetime('now'))
                );
                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL,
                    difficulty TEXT DEFAULT 'easy',
                    topic TEXT DEFAULT 'Разное',
                    points INTEGER DEFAULT 10,
                    time_limit REAL DEFAULT 3.0,
                    memory_limit INTEGER DEFAULT 64,
                    example_input TEXT DEFAULT '',
                    example_output TEXT DEFAULT '',
                    test_cases TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS attempts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    task_id INTEGER NOT NULL,
                    code TEXT NOT NULL,
                    passed INTEGER DEFAULT 0,
                    total INTEGER DEFAULT 0,
                    score INTEGER DEFAULT 0,
                    time_ms INTEGER DEFAULT 0,
                    memory_mb REAL DEFAULT 0,
                    created_at TEXT DEFAULT (datetime('now'))
                );
                CREATE TABLE IF NOT EXISTS user_scores (
                    user_id INTEGER PRIMARY KEY,
                    task_id INTEGER NOT NULL,
                    best_score INTEGER DEFAULT 0
                );
            """)
            # Добавляем колонки если их нет (для существующей базы)
            try:
                conn.execute("ALTER TABLE tasks ADD COLUMN topic TEXT DEFAULT 'Разное'")
            except:
                pass
            try:
                conn.execute("ALTER TABLE attempts ADD COLUMN time_ms INTEGER DEFAULT 0")
            except:
                pass
            try:
                conn.execute("ALTER TABLE attempts ADD COLUMN memory_mb REAL DEFAULT 0")
            except:
                pass

    def add_user(self, user_id: int, username: str):
        with self._conn() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO users (id, username) VALUES (?, ?)",
                (user_id, username)
            )

    def get_all_tasks(self) -> List[Dict]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT id, title, difficulty, topic, points FROM tasks ORDER BY topic, id"
            ).fetchall()
        return [dict(r) for r in rows]

    def get_topics(self) -> List[str]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT DISTINCT topic FROM tasks ORDER BY topic"
            ).fetchall()
        return [r["topic"] for r in rows]

    def get_tasks_by_topic(self, topic: str) -> List[Dict]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT id, title, difficulty, topic, points FROM tasks WHERE topic=? ORDER BY id",
                (topic,)
            ).fetchall()
        return [dict(r) for r in rows]

    def get_task(self, task_id: int) -> Optional[Dict]:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM tasks WHERE id = ?", (task_id,)
            ).fetchone()
        return dict(row) if row else None

    def get_tasks_count(self) -> int:
        with self._conn() as conn:
            return conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]

    def add_task(self, title, description, difficulty, points,
                 time_limit, memory_limit, example_input,
                 example_output, test_cases, topic="Разное") -> int:
        with self._conn() as conn:
            cur = conn.execute(
                """INSERT INTO tasks (title, description, difficulty, points,
                   time_limit, memory_limit, example_input, example_output,
                   test_cases, topic) VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (title, description, difficulty, points, time_limit,
                 memory_limit, example_input, example_output,
                 json.dumps(test_cases), topic)
            )
            return cur.lastrowid

    def save_attempt(self, user_id, task_id, code, passed, total,
                     score, time_ms=0, memory_mb=0.0):
        with self._conn() as conn:
            conn.execute(
                """INSERT INTO attempts
                   (user_id, task_id, code, passed, total, score, time_ms, memory_mb)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (user_id, task_id, code, passed, total, score, time_ms, memory_mb)
            )
            conn.execute(
                """INSERT INTO user_scores (user_id, task_id, best_score)
                   VALUES (?,?,?)
                   ON CONFLICT(user_id) DO UPDATE SET
                   best_score = MAX(best_score, excluded.best_score),
                   task_id = excluded.task_id""",
                (user_id, task_id, score)
            )

    def get_user_solved(self, user_id: int) -> List[Dict]:
        with self._conn() as conn:
            rows = conn.execute(
                """SELECT DISTINCT task_id FROM attempts
                   WHERE user_id=? AND passed=total AND total>0""",
                (user_id,)
            ).fetchall()
        return [dict(r) for r in rows]

    def get_user_stats(self, user_id: int) -> Dict:
        with self._conn() as conn:
            solved = conn.execute(
                """SELECT COUNT(DISTINCT task_id) as cnt FROM attempts
                   WHERE user_id=? AND passed=total AND total>0""",
                (user_id,)
            ).fetchone()["cnt"]
            total_points = conn.execute(
                "SELECT COALESCE(SUM(best_score),0) as pts FROM user_scores WHERE user_id=?",
                (user_id,)
            ).fetchone()["pts"]
            total_attempts = conn.execute(
                "SELECT COUNT(*) as cnt FROM attempts WHERE user_id=?",
                (user_id,)
            ).fetchone()["cnt"]
        return {
            "solved_count": solved,
            "total_points": total_points,
            "total_attempts": total_attempts
        }

    def get_leaderboard(self, limit: int = 10) -> List[Dict]:
        with self._conn() as conn:
            rows = conn.execute(
                """SELECT u.username,
                          COALESCE(SUM(s.best_score),0) as total_points,
                          COUNT(DISTINCT s.task_id) as solved_count
                   FROM users u
                   LEFT JOIN user_scores s ON u.id=s.user_id
                   GROUP BY u.id
                   ORDER BY total_points DESC
                   LIMIT ?""",
                (limit,)
            ).fetchall()
        return [dict(r) for r in rows]