from app.common.errors import ConflictError

from .helpers import ApiTestCase


class TransactionTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.h = self.auth()
        self.acc = self.make_account(self.h, "Картка", "1000.00")["id"]
        self.food = self.cat_id(self.h, "Продукти")
        self.salary = self.cat_id(self.h, "Зарплата")

    def balance(self, acc=None):
        accs = self.call("get", "/api/accounts", self.h).get_json()["accounts"]
        return next(a["current_balance"] for a in accs if a["id"] == (acc or self.acc))

    def test_expense_and_income_change_balance(self):
        self.assertEqual(self.tx(self.h, self.acc, self.food, "150.25").status_code, 201)
        self.assertEqual(self.balance(), "849.75")
        self.tx(self.h, self.acc, self.salary, "500.00", "income")
        self.assertEqual(self.balance(), "1349.75")

    def test_validation_rules(self):
        for amount in ("0", "-1", "10.999", "abc"):
            self.assertEqual(self.tx(self.h, self.acc, self.food, amount).status_code, 400, amount)
        # категорія іншого типу
        self.assertEqual(self.tx(self.h, self.acc, self.salary, "10").status_code, 400)
        self.assertEqual(self.tx(self.h, self.acc, self.food, "10", date="2026-13-01").status_code, 400)

    def test_idempotency_by_uuid(self):
        body = {"uuid": "same", "type": "expense", "amount": "100", "date": "2026-11-10",
                "account_id": self.acc, "category_id": self.food}
        r1 = self.call("post", "/api/transactions", self.h, json=body)
        r2 = self.call("post", "/api/transactions", self.h, json=body)
        self.assertEqual((r1.status_code, r2.status_code), (201, 200))
        self.assertEqual(self.balance(), "900.00")          # списано лише один раз

    def test_negative_balance_needs_confirmation(self):
        r = self.tx(self.h, self.acc, self.food, "1500.00")
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.get_json()["error"]["code"], "negative_balance")
        self.assertEqual(self.balance(), "1000.00")
        self.assertEqual(self.tx(self.h, self.acc, self.food, "1500.00",
                                 confirm_negative=True).status_code, 201)
        self.assertEqual(self.balance(), "-500.00")

    def test_update_and_delete_recalculate_balance(self):
        tx = self.tx(self.h, self.acc, self.food, "100.00").get_json()
        body = {"type": "expense", "amount": "40.00", "date": "2026-11-11",
                "account_id": self.acc, "category_id": self.food}
        self.assertEqual(self.call("put", f"/api/transactions/{tx['id']}", self.h, json=body).status_code, 200)
        self.assertEqual(self.balance(), "960.00")
        self.call("delete", f"/api/transactions/{tx['id']}", self.h)
        self.assertEqual(self.balance(), "1000.00")

    def test_search_filters_and_pagination(self):
        for i in range(5):
            self.tx(self.h, self.acc, self.food, f"{10 + i}.00", comment=f"кава {i}")
        self.tx(self.h, self.acc, self.salary, "300.00", "income")
        r = self.call("get", "/api/transactions?type=expense&q=КАВА&page_size=2&page=2", self.h).get_json()
        self.assertEqual((r["total"], len(r["items"])), (5, 2))
        self.assertEqual(r["sum_expense"], "60.00")
        r = self.call("get", "/api/transactions?min_amount=12&max_amount=13", self.h).get_json()
        self.assertEqual(r["total"], 2)

    def test_transfer_keeps_total_and_excluded_from_stats(self):
        b = self.make_account(self.h, "Готівка", "0", "cash")["id"]
        r = self.call("post", "/api/transfers", self.h, json={
            "from_account_id": self.acc, "to_account_id": b, "amount": "300.00", "date": "2026-11-12"})
        self.assertEqual(r.status_code, 201)
        self.assertEqual((self.balance(), self.balance(b)), ("700.00", "300.00"))
        self.assertEqual(self.call("get", "/api/accounts", self.h).get_json()["total_active"], "1000.00")
        s = self.call("get", "/api/stats/summary?start=2026-11-01&end=2026-11-30", self.h).get_json()
        self.assertEqual((s["income"], s["expense"]), ("0.00", "0.00"))

    def test_transfer_same_account_rejected(self):
        r = self.call("post", "/api/transfers", self.h, json={
            "from_account_id": self.acc, "to_account_id": self.acc, "amount": "1", "date": "2026-11-12"})
        self.assertEqual(r.status_code, 400)

    def test_transfer_rollback_on_failure(self):
        """Збій у середині переказу не змінює жодного балансу (FR-013, п. 3)."""
        b = self.make_account(self.h, "Готівка", "0", "cash")["id"]
        repo = self.svc.transactions.account_repo
        original = repo.adjust_balance
        calls = {"n": 0}

        def broken(acc_id, delta):
            calls["n"] += 1
            if calls["n"] == 2:                      # падаємо на другому оновленні
                raise RuntimeError("збій БД")
            original(acc_id, delta)

        repo.adjust_balance = broken
        with self.assertRaises(RuntimeError):
            self.svc.transactions.create_transfer(1, {
                "from_account_id": self.acc, "to_account_id": b,
                "amount": "300.00", "date": "2026-11-12"})
        repo.adjust_balance = original
        self.assertEqual((self.balance(), self.balance(b)), ("1000.00", "0.00"))
        self.assertEqual(self.svc.db.conn.execute("SELECT COUNT(*) FROM transfer").fetchone()[0], 0)

    def test_transfer_update_and_delete(self):
        b = self.make_account(self.h, "Готівка", "0", "cash")["id"]
        tr = self.call("post", "/api/transfers", self.h, json={
            "from_account_id": self.acc, "to_account_id": b, "amount": "300", "date": "2026-11-12"}).get_json()
        self.call("put", f"/api/transfers/{tr['id']}", self.h, json={
            "from_account_id": self.acc, "to_account_id": b, "amount": "100", "date": "2026-11-12"})
        self.assertEqual((self.balance(), self.balance(b)), ("900.00", "100.00"))
        self.call("delete", f"/api/transfers/{tr['id']}", self.h)
        self.assertEqual((self.balance(), self.balance(b)), ("1000.00", "0.00"))
