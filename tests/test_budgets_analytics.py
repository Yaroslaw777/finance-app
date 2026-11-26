from .helpers import ApiTestCase


class BudgetTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.h = self.auth()
        self.acc = self.make_account(self.h, initial="5000.00")["id"]
        self.food = self.cat_id(self.h, "Продукти")
        self.budget = self.call("post", "/api/budgets", self.h, json={
            "category_id": self.food, "period_start": "2026-11-01",
            "period_end": "2026-11-30", "limit": "1000.00"}).get_json()

    def notes(self):
        return self.call("get", "/api/notifications", self.h).get_json()["notifications"]

    def state(self):
        return self.call("get", "/api/budgets", self.h).get_json()["budgets"][0]

    def test_threshold_and_exceeded_notifications_without_duplicates(self):
        self.tx(self.h, self.acc, self.food, "700.00")
        self.assertEqual((self.state()["state"], len(self.notes())), ("normal", 0))
        self.tx(self.h, self.acc, self.food, "150.00")            # 85 % >= 80 %
        self.assertEqual((self.state()["state"], len(self.notes())), ("warning", 1))
        self.tx(self.h, self.acc, self.food, "10.00")             # 86 % — без дубліката
        self.assertEqual(len(self.notes()), 1)
        self.tx(self.h, self.acc, self.food, "200.00")            # 106 %
        self.assertEqual((self.state()["state"], len(self.notes())), ("exceeded", 2))
        self.assertEqual(self.state()["remaining"], "-60.00")

    def test_delete_transaction_recalculates_budget(self):
        tx = self.tx(self.h, self.acc, self.food, "900.00").get_json()
        self.assertEqual(self.state()["used"], "900.00")
        self.call("delete", f"/api/transactions/{tx['id']}", self.h)
        self.assertEqual(self.state()["used"], "0.00")

    def test_overlapping_period_and_income_category_rejected(self):
        r = self.call("post", "/api/budgets", self.h, json={
            "category_id": self.food, "period_start": "2026-11-15",
            "period_end": "2026-12-15", "limit": "10"})
        self.assertEqual(r.status_code, 409)
        r = self.call("post", "/api/budgets", self.h, json={
            "category_id": self.cat_id(self.h, "Зарплата"), "period_start": "2026-11-01",
            "period_end": "2026-11-30", "limit": "10"})
        self.assertEqual(r.status_code, 400)

    def test_events_written_to_audit_log(self):
        self.tx(self.h, self.acc, self.food, "10.00")
        types = [e["event_type"] for e in self.svc.audit.recent()]
        self.assertIn("transaction_created", types)
        self.assertIn("login_ok", types)


class AnalyticsTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.h = self.auth()
        self.acc = self.make_account(self.h, initial="0")["id"]
        self.food, self.tr = self.cat_id(self.h, "Продукти"), self.cat_id(self.h, "Транспорт")
        self.sal = self.cat_id(self.h, "Зарплата")
        self.tx(self.h, self.acc, self.sal, "3000.00", "income", date="2026-11-01")
        self.tx(self.h, self.acc, self.food, "600.00", date="2026-11-05", comment="Сільпо")
        self.tx(self.h, self.acc, self.tr, "300.00", date="2026-11-20")

    Q = "start=2026-11-01&end=2026-11-30"

    def test_summary(self):
        s = self.call("get", f"/api/stats/summary?{self.Q}", self.h).get_json()
        self.assertEqual((s["income"], s["expense"], s["net"]), ("3000.00", "900.00", "2100.00"))
        self.assertEqual(s["avg_daily_expense"], "30.00")
        self.assertEqual(s["top_expense_categories"][0]["name"], "Продукти")

    def test_pie_sums_to_total_and_dynamics(self):
        pie = self.call("get", f"/api/stats/expenses-by-category?{self.Q}", self.h).get_json()["items"]
        self.assertEqual(sum(float(i["total"]) for i in pie), 900.0)
        dyn = self.call("get", f"/api/stats/dynamics?{self.Q}&step=month", self.h).get_json()["items"]
        self.assertEqual(dyn, [{"bucket": "2026-11", "income": "3000.00", "expense": "900.00"}])

    def test_bad_period_rejected(self):
        r = self.call("get", "/api/stats/summary?start=2026-12-01&end=2026-11-01", self.h)
        self.assertEqual(r.status_code, 400)

    def test_csv_export_utf8(self):
        r = self.call("get", f"/api/reports/export?{self.Q}&format=csv", self.h)
        text = r.data.decode("utf-8-sig")
        self.assertIn("Сільпо", text)
        self.assertEqual(len(text.strip().splitlines()), 4)     # заголовок + 3 рядки

    def test_pdf_export(self):
        r = self.call("get", f"/api/reports/export?{self.Q}&format=pdf", self.h)
        self.assertTrue(r.data.startswith(b"%PDF"))
