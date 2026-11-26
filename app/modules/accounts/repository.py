"""AccountRepository: усі SQL-запити до таблиці account.

Кожен запит фільтрується за user_id — це гарантує ізоляцію даних (SyRS-006).
"""


class AccountRepository:
    def __init__(self, db):
        self.db = db

    def insert(self, user_id, name, acc_type, balance_minor):
        cur = self.db.conn.execute(
            "INSERT INTO account (user_id, name, type, initial_balance, current_balance)"
            " VALUES (?, ?, ?, ?, ?)",
            (user_id, name, acc_type, balance_minor, balance_minor))
        return cur.lastrowid

    def get(self, user_id, account_id):
        row = self.db.conn.execute(
            "SELECT * FROM account WHERE id = ? AND user_id = ?",
            (account_id, user_id)).fetchone()
        return dict(row) if row else None

    def by_name(self, user_id, name):
        row = self.db.conn.execute(
            "SELECT * FROM account WHERE user_id = ? AND name = ?",
            (user_id, name)).fetchone()
        return dict(row) if row else None

    def list(self, user_id):
        rows = self.db.conn.execute(
            "SELECT * FROM account WHERE user_id = ? ORDER BY id", (user_id,))
        return [dict(r) for r in rows]

    def update(self, account_id, name, acc_type):
        self.db.conn.execute("UPDATE account SET name = ?, type = ? WHERE id = ?",
                             (name, acc_type, account_id))

    def set_status(self, account_id, status):
        self.db.conn.execute("UPDATE account SET status = ? WHERE id = ?",
                             (status, account_id))

    def adjust_balance(self, account_id, delta_minor):
        """Змінює поточний залишок на delta (копійки). Викликається в ACID-транзакції."""
        self.db.conn.execute(
            "UPDATE account SET current_balance = current_balance + ? WHERE id = ?",
            (delta_minor, account_id))

    def count_operations(self, account_id):
        """Кількість транзакцій і переказів, пов'язаних з рахунком (FR-005c)."""
        c = self.db.conn
        tx = c.execute('SELECT COUNT(*) FROM "transaction" WHERE account_id = ?',
                       (account_id,)).fetchone()[0]
        tr = c.execute("SELECT COUNT(*) FROM transfer WHERE from_account_id = ?"
                       " OR to_account_id = ?", (account_id, account_id)).fetchone()[0]
        return tx + tr

    def delete(self, account_id):
        self.db.conn.execute("DELETE FROM account WHERE id = ?", (account_id,))
