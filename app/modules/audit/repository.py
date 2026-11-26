"""Шар доступу до даних журналу подій EventLog."""


class EventLogRepository:
    def __init__(self, db):
        self.db = db

    def insert(self, user_id, event_type, description, created_at):
        self.db.conn.execute(
            "INSERT INTO event_log (user_id, event_type, description, created_at)"
            " VALUES (?, ?, ?, ?)",
            (user_id, event_type, description, created_at))

    def list(self, user_id=None, limit=100):
        sql = "SELECT * FROM event_log"
        args = []
        if user_id is not None:
            sql += " WHERE user_id = ?"
            args.append(user_id)
        sql += " ORDER BY id DESC LIMIT ?"
        args.append(limit)
        return [dict(r) for r in self.db.conn.execute(sql, args)]
