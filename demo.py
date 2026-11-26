"""Демонстраційний сценарій: головний шлях користувача через REST API."""
import json
from app import create_app
from app.config import Config

app = create_app(Config)
c = app.test_client()
H = {}


def show(title, resp, keys=None):
    data = resp.get_json() if resp.is_json else None
    if keys and isinstance(data, dict):
        data = {k: data[k] for k in keys if k in data}
    print(f"\n>>> {title}\nHTTP {resp.status_code}")
    print(json.dumps(data, ensure_ascii=False, indent=2))


r = c.post("/api/auth/register", json={"name": "Ярослав", "email": "demo@pulyui.ua", "password": "Passw0rd1"})
show("POST /api/auth/register", r)
r = c.post("/api/auth/login", json={"email": "demo@pulyui.ua", "password": "Passw0rd1"})
H = {"Authorization": "Bearer " + r.get_json()["token"]}
print("\n>>> POST /api/auth/login\nHTTP", r.status_code, "(токен JWT отримано)")
card = c.post("/api/accounts", headers=H, json={"name": "Картка", "type": "card", "initial_balance": "5000"}).get_json()
cash = c.post("/api/accounts", headers=H, json={"name": "Готівка", "type": "cash", "initial_balance": "500"}).get_json()
cats = {x["name"]: x["id"] for x in c.get("/api/categories", headers=H).get_json()["categories"]}
b = c.post("/api/budgets", headers=H, json={"category_id": cats["Продукти"], "period_start": "2026-11-01", "period_end": "2026-11-30", "limit": "1000"})
show("POST /api/budgets (ліміт 1000 UAH)", b)

def spend(uuid, amount, comment):
    return c.post("/api/transactions", headers=H, json={"uuid": uuid, "type": "expense", "amount": amount,
                  "date": "2026-11-10", "account_id": card["id"], "category_id": cats["Продукти"], "comment": comment})

show("POST /api/transactions (витрата 700.00)", spend("d-1", "700.00", "Сільпо"))
show("POST /api/transactions (витрата 150.00 -> 85% бюджету)", spend("d-2", "150.00", "Аврора"))
show("POST /api/transactions (повтор UUID d-2 — дубліката немає)", spend("d-2", "150.00", "Аврора"))
show("POST /api/transactions (суму 10.999 відхилено)", spend("d-3", "10.999", "помилка"))
show("POST /api/transfers (картка -> готівка 1000.00)", c.post("/api/transfers", headers=H, json={
     "from_account_id": card["id"], "to_account_id": cash["id"], "amount": "1000.00", "date": "2026-11-12"}))
show("GET /api/accounts", c.get("/api/accounts", headers=H))
show("GET /api/notifications", c.get("/api/notifications", headers=H), ["notifications"])
show("GET /api/stats/summary", c.get("/api/stats/summary?start=2026-11-01&end=2026-11-30", headers=H))
r = c.get("/api/reports/export?start=2026-11-01&end=2026-11-30&format=csv", headers=H)
print("\n>>> GET /api/reports/export?format=csv\nHTTP", r.status_code, r.mimetype)
print(r.data.decode("utf-8-sig"))
