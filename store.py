"""Tiny SQLite store for student profiles and recent chat history."""
import json
import os
import sqlite3

DB_PATH = os.getenv("DB_PATH", "/data/careerbot.db")
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

_conn = sqlite3.connect(DB_PATH, check_same_thread=False)
_conn.execute(
    "CREATE TABLE IF NOT EXISTS users ("
    "user_id INTEGER PRIMARY KEY, interests TEXT, skills TEXT, goals TEXT, history TEXT DEFAULT '[]')"
)
_conn.commit()

MAX_HISTORY = 10  # messages kept for context


def save_profile(user_id: int, interests: str, skills: str, goals: str) -> None:
    _conn.execute(
        "INSERT INTO users (user_id, interests, skills, goals, history) VALUES (?,?,?,?, '[]') "
        "ON CONFLICT(user_id) DO UPDATE SET interests=excluded.interests, "
        "skills=excluded.skills, goals=excluded.goals, history='[]'",
        (user_id, interests, skills, goals),
    )
    _conn.commit()


def get_profile(user_id: int) -> dict | None:
    row = _conn.execute(
        "SELECT interests, skills, goals FROM users WHERE user_id=?", (user_id,)
    ).fetchone()
    if not row or not row[0]:
        return None
    return {"interests": row[0], "skills": row[1], "goals": row[2]}


def profile_text(user_id: int) -> str:
    p = get_profile(user_id)
    if not p:
        return ""
    return f"Interests: {p['interests']}\nSkills: {p['skills']}\nGoals: {p['goals']}"


def get_history(user_id: int) -> list[dict]:
    row = _conn.execute("SELECT history FROM users WHERE user_id=?", (user_id,)).fetchone()
    return json.loads(row[0]) if row else []


def add_history(user_id: int, user_text: str, bot_text: str) -> None:
    _conn.execute("INSERT OR IGNORE INTO users (user_id, history) VALUES (?, '[]')", (user_id,))
    hist = get_history(user_id)
    hist += [{"role": "user", "text": user_text}, {"role": "model", "text": bot_text}]
    hist = hist[-MAX_HISTORY:]
    _conn.execute("UPDATE users SET history=? WHERE user_id=?", (json.dumps(hist), user_id))
    _conn.commit()


def reset(user_id: int) -> None:
    _conn.execute("DELETE FROM users WHERE user_id=?", (user_id,))
    _conn.commit()
