"""Серверна SQL-агрегація статистики (SyRS-012). Перекази сюди не входять."""
TX = '"transaction"'


class AnalyticsRepository:
    def __init__(self, db):
        self.db = db

    def totals(self, user_id, start, end):
        rows = self.db.conn.execute(
            f"SELECT type, COALESCE(SUM(amount),0) FROM {TX}"
            " WHERE user_id=? AND date BETWEEN ? AND ? GROUP BY type",
            (user_id, start, end)).fetchall()
        return {r[0]: r[1] for r in rows}

    def by_category(self, user_id, start, end, tx_type="expense"):
        return [dict(r) for r in self.db.conn.execute(
            f"SELECT c.id AS category_id, c.name AS name, SUM(t.amount) AS total"
            f" FROM {TX} t JOIN category c ON c.id = t.category_id"
            " WHERE t.user_id=? AND t.type=? AND t.date BETWEEN ? AND ?"
            " GROUP BY c.id ORDER BY total DESC", (user_id, tx_type, start, end))]

    def dynamics(self, user_id, start, end, step):
        key = {"day": "date", "week": "strftime('%Y-W%W', date)",
               "month": "substr(date, 1, 7)"}[step]
        return [dict(r) for r in self.db.conn.execute(
            f"SELECT {key} AS bucket, type, SUM(amount) AS total FROM {TX}"
            " WHERE user_id=? AND date BETWEEN ? AND ? GROUP BY bucket, type"
            " ORDER BY bucket", (user_id, start, end))]
