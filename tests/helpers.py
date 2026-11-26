"""Спільна база для тестів: застосунок у пам'яті з керованим годинником."""
import unittest
from datetime import datetime, timedelta

from app import create_app
from app.config import Config


class FakeClock:
    def __init__(self):
        self.now = datetime(2026, 11, 26, 12, 0, 0)

    def __call__(self):
        return self.now

    def advance(self, **kw):
        self.now += timedelta(**kw)


class ApiTestCase(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        clock = self.clock

        class TestConfig(Config):
            CLOCK = staticmethod(clock)

        self.app = create_app(TestConfig)
        self.client = self.app.test_client()
        self.svc = self.app.extensions["services"]
        self._n = 0

    # --- допоміжні виклики API ---
    def register(self, email="a@test.ua", password="Passw0rd1"):
        return self.client.post("/api/auth/register",
                                json={"name": "Тест", "email": email, "password": password})

    def login(self, email="a@test.ua", password="Passw0rd1"):
        return self.client.post("/api/auth/login", json={"email": email, "password": password})

    def auth(self, email="a@test.ua"):
        self.register(email)
        token = self.login(email).get_json()["token"]
        return {"Authorization": f"Bearer {token}"}

    def call(self, method, url, h, **kw):
        return getattr(self.client, method)(url, headers=h, **kw)

    def make_account(self, h, name="Картка", initial="1000.00", typ="card"):
        return self.call("post", "/api/accounts", h,
                         json={"name": name, "type": typ, "initial_balance": initial}).get_json()

    def cat_id(self, h, name):
        cats = self.call("get", "/api/categories", h).get_json()["categories"]
        return next(c["id"] for c in cats if c["name"] == name)

    def tx(self, h, account_id, category_id, amount, typ="expense",
           date="2026-11-10", **extra):
        self._n += 1
        body = {"uuid": f"u-{self._n}", "type": typ, "amount": amount, "date": date,
                "account_id": account_id, "category_id": category_id, **extra}
        return self.call("post", "/api/transactions", h, json=body)
