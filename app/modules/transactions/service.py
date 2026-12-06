"""TransactionModule: доходи, витрати та внутрішні перекази (FR-009 – FR-013).

Центральний модуль системи. Він єдиний змінює баланси рахунків, виконує
парні операції в одній ACID-транзакції БД та публікує події в EventPublisher.
"""
from datetime import date as date_cls

from ...common.errors import ConflictError, NotFoundError, ValidationError
from ...common.events import TransactionChangedEvent
from ...common.money import from_minor, fmt, parse_amount, to_minor

TX_TYPES = ("income", "expense")


def parse_date(value):
    """Формат РРРР-ММ-ДД (SRS 8.3)."""
    try:
        return date_cls.fromisoformat(str(value)).isoformat()
    except ValueError:
        raise ValidationError("Дата має бути у форматі РРРР-ММ-ДД")


class TransactionService:
    def __init__(self, db, tx_repo, account_repo, category_repo, publisher, config):
        self.db, self.tx_repo = db, tx_repo
        self.account_repo, self.category_repo = account_repo, category_repo
        self.publisher, self.cfg = publisher, config

    # ---------- допоміжні методи ----------
    def _view(self, tx):
        return {"id": tx["id"], "uuid": tx["uuid"], "type": tx["type"],
                "account_id": tx["account_id"], "category_id": tx["category_id"],
                "amount": fmt(from_minor(tx["amount"])), "date": tx["date"],
                "comment": tx["comment"]}

    @staticmethod
    def _signed(tx_type, amount_minor):
        """Вплив операції на баланс: дохід збільшує, витрата зменшує."""
        return amount_minor if tx_type == "income" else -amount_minor

    def _validate(self, user_id, data, *, need_active_account=True):
        """Спільна валідація для FR-009 та FR-010."""
        tx_type = data.get("type")
        if tx_type not in TX_TYPES:
            raise ValidationError("Тип операції: income або expense")
        amount = parse_amount(data.get("amount"))
        date = parse_date(data.get("date"))
        comment = (data.get("comment") or "").strip()
        if len(comment) > 255:
            raise ValidationError("Коментар не довший за 255 символів")
        account = self.account_repo.get(user_id, data.get("account_id"))
        if not account:
            raise NotFoundError("Рахунок не знайдено")
        if need_active_account and account["status"] != "active":
            raise ConflictError("Архівний рахунок не можна обрати для нової операції")
        category = self.category_repo.get(user_id, data.get("category_id"))
        if not category:
            raise NotFoundError("Категорію не знайдено")
        if category["type"] != tx_type:
            raise ValidationError("Тип категорії не відповідає типу операції")
        return tx_type, to_minor(amount), date, comment, account, category

    def _event(self, user_id, action, tx):
        return TransactionChangedEvent(
            user_id=user_id, action=action, tx_id=tx["id"], tx_type=tx["type"],
            category_id=tx["category_id"], amount=from_minor(tx["amount"]),
            date=tx["date"])

    # ---------- FR-009: додавання ----------
    def create_transaction(self, user_id, data, confirm_negative=False):
        """Повертає (транзакція, created). created=False — повторний запит з тим же UUID."""
        uuid = (data.get("uuid") or "").strip()
        if not uuid or len(uuid) > 64:
            raise ValidationError("Потрібен унікальний ідентифікатор запиту uuid")
        existing = self.tx_repo.by_uuid(user_id, uuid)
        if existing:                       # ідемпотентність: дубліката не створюємо
            return self._view(existing), False
        tx_type, amount, date, comment, account, _ = self._validate(user_id, data)
        # альтернативний потік 5а: від'ємний баланс потребує підтвердження
        if (tx_type == "expense" and account["current_balance"] - amount < 0
                and not confirm_negative):
            raise ConflictError("Витрата перевищує залишок на рахунку: "
                                "потрібне підтвердження", code="negative_balance")
        with self.db.transaction():        # запис + баланс — атомарно
            tx_id = self.tx_repo.insert(uuid, user_id, account["id"],
                                        data["category_id"], tx_type, amount,
                                        date, comment)
            self.account_repo.adjust_balance(account["id"], self._signed(tx_type, amount))
        tx = self.tx_repo.get(user_id, tx_id)
        self.publisher.publish(self._event(user_id, "created", tx))   # лише після COMMIT
        return self._view(tx), True

    # ---------- FR-010: редагування ----------
    def update_transaction(self, user_id, tx_id, data, confirm_negative=False):
        old = self.tx_repo.get(user_id, tx_id)
        if not old:
            raise NotFoundError("Транзакцію не знайдено")
        # старий архівний рахунок залишати можна, нового — лише активний
        same_account = data.get("account_id") == old["account_id"]
        tx_type, amount, date, comment, account, _ = self._validate(
            user_id, data, need_active_account=not same_account)
        with self.db.transaction():
            # 1) скасовуємо вплив старої операції, 2) застосовуємо нову
            self.account_repo.adjust_balance(
                old["account_id"], -self._signed(old["type"], old["amount"]))
            fresh = self.account_repo.get(user_id, account["id"])
            if (tx_type == "expense" and fresh["current_balance"] - amount < 0
                    and not confirm_negative):
                raise ConflictError("Витрата перевищує залишок на рахунку: "
                                    "потрібне підтвердження", code="negative_balance")
            self.tx_repo.update(tx_id, account["id"], data["category_id"],
                                tx_type, amount, date, comment)
            self.account_repo.adjust_balance(account["id"], self._signed(tx_type, amount))
        new = self.tx_repo.get(user_id, tx_id)
        self.publisher.publish(self._event(user_id, "updated", new))
        if old["category_id"] != new["category_id"]:   # перерахунок старого бюджету
            self.publisher.publish(self._event(user_id, "updated", old))
        return self._view(new)

    # ---------- FR-011: видалення ----------
    def delete_transaction(self, user_id, tx_id):
        tx = self.tx_repo.get(user_id, tx_id)
        if not tx:
            raise NotFoundError("Транзакцію не знайдено")
        with self.db.transaction():
            self.tx_repo.delete(tx_id)
            self.account_repo.adjust_balance(
                tx["account_id"], -self._signed(tx["type"], tx["amount"]))
        self.publisher.publish(self._event(user_id, "deleted", tx))

    # ---------- FR-012: пошук і фільтрація ----------
    def search_paginated(self, user_id, filters, page=1, page_size=20):
        page = max(int(page or 1), 1)
        page_size = min(max(int(page_size or 20), 1), self.cfg.MAX_PAGE_SIZE)
        flt = dict(filters)
        for key in ("date_from", "date_to"):
            if flt.get(key):
                flt[key] = parse_date(flt[key])
        for src, dst in (("min_amount", "min_minor"), ("max_amount", "max_minor")):
            if flt.get(src) not in (None, ""):
                flt[dst] = to_minor(parse_amount(flt[src], allow_zero=True))
        rows, total, sums = self.tx_repo.search(user_id, flt, page_size,
                                                (page - 1) * page_size)
        return {"items": [self._view(r) for r in rows], "total": total,
                "page": page, "page_size": page_size,
                "sum_income": fmt(from_minor(sums.get("income", 0))),
                "sum_expense": fmt(from_minor(sums.get("expense", 0)))}

    # ---------- FR-013: внутрішні перекази ----------
    def _transfer_args(self, user_id, data, *, old=None):
        """Валідація переказу: різні активні рахунки одного користувача."""
        from_id, to_id = data.get("from_account_id"), data.get("to_account_id")
        if from_id == to_id:
            raise ValidationError("Рахунок-джерело і отримувач мають бути різними")
        amount = to_minor(parse_amount(data.get("amount")))
        date = parse_date(data.get("date"))
        accounts = []
        for acc_id, old_id in ((from_id, old and old["from_account_id"]),
                               (to_id, old and old["to_account_id"])):
            acc = self.account_repo.get(user_id, acc_id)
            if not acc:
                raise NotFoundError("Рахунок не знайдено")
            # архівний рахунок не можна обирати заново (FR-013, п. 5)
            if acc["status"] != "active" and acc_id != old_id:
                raise ConflictError("Архівний рахунок не можна обрати для переказу")
            accounts.append(acc)
        return from_id, to_id, amount, date, (data.get("comment") or "").strip()

    def create_transfer(self, user_id, data):
        from_id, to_id, amount, date, comment = self._transfer_args(user_id, data)
        with self.db.transaction():        # обидва баланси — або обидва, або жоден
            tr_id = self.tx_repo.insert_transfer(user_id, from_id, to_id,
                                                 amount, date, comment)
            self.account_repo.adjust_balance(from_id, -amount)
            self.account_repo.adjust_balance(to_id, amount)
        return self._transfer_view(self.tx_repo.get_transfer(user_id, tr_id))

    def list_transfers(self, user_id):
        return [self._transfer_view(t) for t in self.tx_repo.list_transfers(user_id)]

    def update_transfer(self, user_id, transfer_id, data):
        old = self.tx_repo.get_transfer(user_id, transfer_id)
        if not old:
            raise NotFoundError("Переказ не знайдено")
        from_id, to_id, amount, date, comment = self._transfer_args(user_id, data, old=old)
        with self.db.transaction():
            self.account_repo.adjust_balance(old["from_account_id"], old["amount"])
            self.account_repo.adjust_balance(old["to_account_id"], -old["amount"])
            self.tx_repo.update_transfer(transfer_id, from_id, to_id, amount, date, comment)
            self.account_repo.adjust_balance(from_id, -amount)
            self.account_repo.adjust_balance(to_id, amount)
        return self._transfer_view(self.tx_repo.get_transfer(user_id, transfer_id))

    def delete_transfer(self, user_id, transfer_id):
        old = self.tx_repo.get_transfer(user_id, transfer_id)
        if not old:
            raise NotFoundError("Переказ не знайдено")
        with self.db.transaction():
            self.account_repo.adjust_balance(old["from_account_id"], old["amount"])
            self.account_repo.adjust_balance(old["to_account_id"], -old["amount"])
            self.tx_repo.delete_transfer(transfer_id)

    @staticmethod
    def _transfer_view(tr):
        return {"id": tr["id"], "from_account_id": tr["from_account_id"],
                "to_account_id": tr["to_account_id"],
                "amount": fmt(from_minor(tr["amount"])), "date": tr["date"],
                "comment": tr["comment"]}
