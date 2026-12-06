"""TransactionRepository: запити до таблиць transaction і transfer.

Усі запити параметризовані (захист від SQL-ін'єкцій, QA-SEC) і містять
фільтр за user_id.
"""

TX = '"transaction"'


class TransactionRepository:
    def __init__(self, db):
        self.db = db

    # ---------- транзакції ----------
    def insert(self, uuid, user_id, account_id, category_id, tx_type,
               amount_minor, date, comment):
        cur = self.db.conn.execute(
            f"INSERT INTO {TX} (uuid, user_id, account_id, category_id, type,"
            " amount, date, comment) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (uuid, user_id, account_id, category_id, tx_type,
             amount_minor, date, comment))
        return cur.lastrowid

    def get(self, user_id, tx_id):
        row = self.db.conn.execute(
            f"SELECT * FROM {TX} WHERE id = ? AND user_id = ?",
            (tx_id, user_id)).fetchone()
        return dict(row) if row else None

    def by_uuid(self, user_id, uuid):
        row = self.db.conn.execute(
            f"SELECT * FROM {TX} WHERE uuid = ? AND user_id = ?",
            (uuid, user_id)).fetchone()
        return dict(row) if row else None

    def update(self, tx_id, account_id, category_id, tx_type, amount_minor,
               date, comment):
        self.db.conn.execute(
            f"UPDATE {TX} SET account_id=?, category_id=?, type=?, amount=?,"
            " date=?, comment=? WHERE id=?",
            (account_id, category_id, tx_type, amount_minor, date, comment, tx_id))

    def delete(self, tx_id):
        self.db.conn.execute(f"DELETE FROM {TX} WHERE id = ?", (tx_id,))

    def count_by_category(self, category_id):
        return self.db.conn.execute(
            f"SELECT COUNT(*) FROM {TX} WHERE category_id = ?",
            (category_id,)).fetchone()[0]

    def reassign_category(self, old_id, new_id):
        self.db.conn.execute(
            f"UPDATE {TX} SET category_id = ? WHERE category_id = ?", (new_id, old_id))

    # ---------- пошук (FR-012) ----------
    @staticmethod
    def _where(user_id, f):
        """Будує WHERE з усіх заданих фільтрів одночасно."""
        sql, args = ["user_id = ?"], [user_id]
        if f.get("date_from"):
            sql.append("date >= ?"); args.append(f["date_from"])
        if f.get("date_to"):
            sql.append("date <= ?"); args.append(f["date_to"])
        if f.get("account_id"):
            sql.append("account_id = ?"); args.append(f["account_id"])
        if f.get("category_id"):
            sql.append("category_id = ?"); args.append(f["category_id"])
        if f.get("type"):
            sql.append("type = ?"); args.append(f["type"])
        if f.get("min_minor") is not None:
            sql.append("amount >= ?"); args.append(f["min_minor"])
        if f.get("max_minor") is not None:
            sql.append("amount <= ?"); args.append(f["max_minor"])
        if f.get("q"):
            sql.append("ulower(comment) LIKE ?"); args.append(f"%{f['q'].lower()}%")
        return " AND ".join(sql), args

    def search(self, user_id, filters, limit, offset):
        where, args = self._where(user_id, filters)
        c = self.db.conn
        total = c.execute(f"SELECT COUNT(*) FROM {TX} WHERE {where}", args).fetchone()[0]
        sums = c.execute(
            f"SELECT type, SUM(amount) FROM {TX} WHERE {where} GROUP BY type",
            args).fetchall()
        rows = c.execute(
            f"SELECT * FROM {TX} WHERE {where} ORDER BY date DESC, id DESC"
            " LIMIT ? OFFSET ?", args + [limit, offset]).fetchall()
        return [dict(r) for r in rows], total, {r[0]: r[1] for r in sums}

    def iterate(self, user_id, filters, batch=500):
        """Ітератор для потокового читання великих вибірок (патерн Iterator)."""
        where, args = self._where(user_id, filters)
        last_id = 0
        while True:
            rows = self.db.conn.execute(
                f"SELECT * FROM {TX} WHERE {where} AND id > ? ORDER BY id LIMIT ?",
                args + [last_id, batch]).fetchall()
            if not rows:
                return
            for r in rows:
                yield dict(r)
            last_id = rows[-1]["id"]

    # ---------- перекази ----------
    def insert_transfer(self, user_id, from_id, to_id, amount_minor, date, comment):
        cur = self.db.conn.execute(
            "INSERT INTO transfer (user_id, from_account_id, to_account_id,"
            " amount, date, comment) VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, from_id, to_id, amount_minor, date, comment))
        return cur.lastrowid

    def get_transfer(self, user_id, transfer_id):
        row = self.db.conn.execute(
            "SELECT * FROM transfer WHERE id = ? AND user_id = ?",
            (transfer_id, user_id)).fetchone()
        return dict(row) if row else None

    def list_transfers(self, user_id, limit=50):
        """Останні перекази користувача (новіші — першими)."""
        rows = self.db.conn.execute(
            "SELECT * FROM transfer WHERE user_id = ? ORDER BY date DESC, id DESC LIMIT ?",
            (user_id, limit)).fetchall()
        return [dict(r) for r in rows]

    def update_transfer(self, transfer_id, from_id, to_id, amount_minor, date, comment):
        self.db.conn.execute(
            "UPDATE transfer SET from_account_id=?, to_account_id=?, amount=?,"
            " date=?, comment=? WHERE id=?",
            (from_id, to_id, amount_minor, date, comment, transfer_id))

    def delete_transfer(self, transfer_id):
        self.db.conn.execute("DELETE FROM transfer WHERE id = ?", (transfer_id,))
