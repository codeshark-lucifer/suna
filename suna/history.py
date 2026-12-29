import sqlite3

from .config import DATA


class History:
    def __init__(self, directory=DATA):
        directory.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(directory / "history.sqlite3")
        self.db.execute("CREATE TABLE IF NOT EXISTS turns (scope TEXT, question TEXT, answer TEXT)")

    def recent(self, scope):
        rows = self.db.execute(
            "SELECT question, answer FROM turns WHERE scope=? ORDER BY rowid DESC LIMIT 10",
            (scope,)).fetchall()
        return [dict(role=role, content=value) for q, a in reversed(rows)
                for role, value in (("user", q), ("assistant", a))]

    def save(self, scope, question, answer):
        with self.db:
            self.db.execute("INSERT INTO turns VALUES (?, ?, ?)", (scope, question, answer))

    def clear(self, scope):
        with self.db:
            self.db.execute("DELETE FROM turns WHERE scope=?", (scope,))
