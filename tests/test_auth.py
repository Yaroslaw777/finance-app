from .helpers import ApiTestCase


class AuthTests(ApiTestCase):
    def test_register_creates_default_categories(self):
        self.assertEqual(self.register().status_code, 201)
        h = self.auth("b@test.ua")
        cats = self.call("get", "/api/categories", h).get_json()["categories"]
        self.assertEqual({c["name"] for c in cats}, {"Зарплата", "Продукти", "Транспорт"})

    def test_weak_password_and_duplicate_email(self):
        self.assertEqual(self.register(password="short").status_code, 400)
        self.register()
        self.assertEqual(self.register().status_code, 409)

    def test_password_is_hashed(self):
        self.register()
        row = self.svc.db.conn.execute("SELECT password_hash FROM user").fetchone()
        self.assertNotIn("Passw0rd1", row[0])

    def test_lock_after_five_failures_then_unlock(self):
        self.register()
        for _ in range(5):
            self.assertEqual(self.login(password="wrong").status_code, 401)
        self.assertEqual(self.login().status_code, 403)       # правильний пароль, але блок
        self.clock.advance(minutes=16)
        self.assertEqual(self.login().status_code, 200)

    def test_session_timeout_and_logout(self):
        h = self.auth()
        self.assertEqual(self.call("get", "/api/accounts", h).status_code, 200)
        self.clock.advance(minutes=31)
        self.assertEqual(self.call("get", "/api/accounts", h).status_code, 401)
        h2 = {"Authorization": "Bearer " + self.login().get_json()["token"]}
        self.call("post", "/api/auth/logout", h2)
        self.assertEqual(self.call("get", "/api/accounts", h2).status_code, 401)

    def test_protected_route_requires_token(self):
        self.assertEqual(self.client.get("/api/accounts").status_code, 401)
