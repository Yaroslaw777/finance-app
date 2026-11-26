"""Шар доступу до даних користувачів (UserRepository)."""


class UserRepository:
    def __init__(self, db):
        self.db = db

    def create(self, name, email, password_hash, created_at):
        cur = self.db.conn.execute(
            "INSERT INTO user (name, email, password_hash, created_at)"
            " VALUES (?, ?, ?, ?)", (name, email, password_hash, created_at))
        return cur.lastrowid

    def by_email(self, email):
        row = self.db.conn.execute(
            "SELECT * FROM user WHERE email = ?", (email,)).fetchone()
        return dict(row) if row else None

    def by_id(self, user_id):
        row = self.db.conn.execute(
            "SELECT * FROM user WHERE id = ?", (user_id,)).fetchone()
        return dict(row) if row else None

    def set_attempts(self, user_id, attempts, locked_until=None):
        self.db.conn.execute(
            "UPDATE user SET failed_attempts = ?, locked_until = ? WHERE id = ?",
            (attempts, locked_until, user_id))
