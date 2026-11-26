"""CategoryRepository: запити до таблиці category."""


class CategoryRepository:
    def __init__(self, db):
        self.db = db

    def insert(self, user_id, name, cat_type):
        cur = self.db.conn.execute(
            "INSERT INTO category (user_id, name, type) VALUES (?, ?, ?)",
            (user_id, name, cat_type))
        return cur.lastrowid

    def get(self, user_id, category_id):
        row = self.db.conn.execute(
            "SELECT * FROM category WHERE id = ? AND user_id = ?",
            (category_id, user_id)).fetchone()
        return dict(row) if row else None

    def by_name_type(self, user_id, name, cat_type):
        row = self.db.conn.execute(
            "SELECT * FROM category WHERE user_id = ? AND name = ? AND type = ?",
            (user_id, name, cat_type)).fetchone()
        return dict(row) if row else None

    def list(self, user_id):
        rows = self.db.conn.execute(
            "SELECT * FROM category WHERE user_id = ? ORDER BY type, name", (user_id,))
        return [dict(r) for r in rows]

    def rename(self, category_id, name):
        self.db.conn.execute("UPDATE category SET name = ? WHERE id = ?",
                             (name, category_id))

    def delete(self, category_id):
        self.db.conn.execute("DELETE FROM category WHERE id = ?", (category_id,))
