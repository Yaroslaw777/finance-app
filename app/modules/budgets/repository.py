"""BudgetRepository: бюджети та сповіщення."""


class BudgetRepository:
    def __init__(self, db):
        self.db = db

    def insert(self, user_id, category_id, start, end, limit_minor, threshold):
        cur = self.db.conn.execute(
            "INSERT INTO budget (user_id, category_id, period_start, period_end,"
            " limit_amount, threshold) VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, category_id, start, end, limit_minor, threshold))
        return cur.lastrowid

    def get(self, user_id, budget_id):
        r = self.db.conn.execute("SELECT * FROM budget WHERE id=? AND user_id=?",
                                 (budget_id, user_id)).fetchone()
        return dict(r) if r else None

    def list(self, user_id):
        return [dict(r) for r in self.db.conn.execute(
            "SELECT * FROM budget WHERE user_id=? ORDER BY period_start", (user_id,))]

    def overlapping(self, user_id, category_id, start, end, exclude_id=None):
        """Бюджети тієї ж категорії з перетином періодів (FR-014)."""
        rows = self.db.conn.execute(
            "SELECT * FROM budget WHERE user_id=? AND category_id=?"
            " AND period_start <= ? AND period_end >= ? AND id <> ?",
            (user_id, category_id, end, start, exclude_id or 0)).fetchall()
        return [dict(r) for r in rows]

    def active_for(self, user_id, category_id, date):
        return [dict(r) for r in self.db.conn.execute(
            "SELECT * FROM budget WHERE user_id=? AND category_id=?"
            " AND period_start <= ? AND period_end >= ?",
            (user_id, category_id, date, date))]

    def update(self, budget_id, start, end, limit_minor, threshold):
        self.db.conn.execute(
            "UPDATE budget SET period_start=?, period_end=?, limit_amount=?,"
            " threshold=? WHERE id=?", (start, end, limit_minor, threshold, budget_id))

    def set_state(self, budget_id, state):
        self.db.conn.execute("UPDATE budget SET last_state=? WHERE id=?",
                             (state, budget_id))

    def delete(self, budget_id):
        self.db.conn.execute("DELETE FROM budget WHERE id=?", (budget_id,))

    def delete_by_category(self, category_id):
        self.db.conn.execute("DELETE FROM budget WHERE category_id=?", (category_id,))

    def spent(self, user_id, category_id, start, end):
        """Фактичні витрати за категорією в межах періоду (копійки)."""
        return self.db.conn.execute(
            'SELECT COALESCE(SUM(amount),0) FROM "transaction" WHERE user_id=?'
            " AND category_id=? AND type='expense' AND date BETWEEN ? AND ?",
            (user_id, category_id, start, end)).fetchone()[0]

    def add_notification(self, user_id, budget_id, kind, message, created_at):
        self.db.conn.execute(
            "INSERT INTO notification (user_id, budget_id, kind, message, created_at)"
            " VALUES (?, ?, ?, ?, ?)", (user_id, budget_id, kind, message, created_at))

    def notifications(self, user_id):
        return [dict(r) for r in self.db.conn.execute(
            "SELECT * FROM notification WHERE user_id=? ORDER BY id DESC", (user_id,))]
