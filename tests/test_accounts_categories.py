from .helpers import ApiTestCase


class AccountTests(ApiTestCase):
    def test_create_list_total_and_archive(self):
        h = self.auth()
        a = self.make_account(h, "Картка", "1000.00")
        self.make_account(h, "Готівка", "250.50", "cash")
        self.assertEqual(self.call("get", "/api/accounts", h).get_json()["total_active"], "1250.50")
        self.call("post", f"/api/accounts/{a['id']}/archive", h)
        self.assertEqual(self.call("get", "/api/accounts", h).get_json()["total_active"], "250.50")

    def test_rejects_bad_amount_and_duplicate_name(self):
        h = self.auth()
        r = self.call("post", "/api/accounts", h,
                      json={"name": "X", "type": "cash", "initial_balance": "-5"})
        self.assertEqual(r.status_code, 400)
        self.make_account(h, "Картка")
        self.assertEqual(self.call("post", "/api/accounts", h,
                         json={"name": "Картка", "type": "card"}).status_code, 409)

    def test_delete_blocked_with_operations(self):
        h = self.auth()
        a = self.make_account(h, initial="0")
        self.tx(h, a["id"], self.cat_id(h, "Зарплата"), "10.00", "income")
        self.assertEqual(self.call("delete", f"/api/accounts/{a['id']}", h).status_code, 409)

    def test_delete_empty_account(self):
        h = self.auth()
        a = self.make_account(h, initial="0")
        self.assertEqual(self.call("delete", f"/api/accounts/{a['id']}", h).status_code, 200)

    def test_data_isolation_between_users(self):
        h1, h2 = self.auth("a@test.ua"), self.auth("b@test.ua")
        a = self.make_account(h1)
        self.assertEqual(self.call("post", f"/api/accounts/{a['id']}/archive", h2).status_code, 404)
        self.assertEqual(self.call("get", "/api/accounts", h2).get_json()["accounts"], [])


class CategoryTests(ApiTestCase):
    def test_same_name_allowed_for_different_types_only(self):
        h = self.auth()
        ok = self.call("post", "/api/categories", h, json={"name": "Інше", "type": "income"})
        ok2 = self.call("post", "/api/categories", h, json={"name": "Інше", "type": "expense"})
        dup = self.call("post", "/api/categories", h, json={"name": "Інше", "type": "expense"})
        self.assertEqual((ok.status_code, ok2.status_code, dup.status_code), (201, 201, 409))

    def test_delete_with_reassign_moves_transactions(self):
        h = self.auth()
        a = self.make_account(h)
        food, transport = self.cat_id(h, "Продукти"), self.cat_id(h, "Транспорт")
        self.tx(h, a["id"], food, "100.00")
        self.assertEqual(self.call("delete", f"/api/categories/{food}", h).status_code, 409)
        r = self.call("delete", f"/api/categories/{food}?replacement_id={transport}", h)
        self.assertEqual(r.status_code, 200)
        items = self.call("get", f"/api/transactions?category_id={transport}", h).get_json()
        self.assertEqual(items["total"], 1)
