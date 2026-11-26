"""AccountModule: керування рахунками та балансами (FR-004 – FR-006)."""
from ...common.errors import ConflictError, NotFoundError, ValidationError
from ...common.money import from_minor, fmt, parse_amount, to_minor

ACCOUNT_TYPES = ("cash", "card", "savings", "other")


class AccountService:
    def __init__(self, repo):
        self.repo = repo

    @staticmethod
    def _view(acc):
        return {"id": acc["id"], "name": acc["name"], "type": acc["type"],
                "status": acc["status"],
                "initial_balance": fmt(from_minor(acc["initial_balance"])),
                "current_balance": fmt(from_minor(acc["current_balance"]))}

    @staticmethod
    def _check_fields(name, acc_type):
        name = (name or "").strip()
        if not name or len(name) > 100:
            raise ValidationError("Назва рахунку: від 1 до 100 символів")
        if acc_type not in ACCOUNT_TYPES:
            raise ValidationError(f"Тип рахунку має бути одним з: {', '.join(ACCOUNT_TYPES)}")
        return name

    def get_owned(self, user_id, account_id):
        """Повертає рахунок лише якщо він належить користувачу (ізоляція даних)."""
        acc = self.repo.get(user_id, account_id)
        if not acc:
            raise NotFoundError("Рахунок не знайдено")
        return acc

    # --- FR-004 ---
    def create(self, user_id, name, acc_type, initial_balance="0"):
        name = self._check_fields(name, acc_type)
        balance = parse_amount(initial_balance, allow_zero=True)
        if self.repo.by_name(user_id, name):
            raise ConflictError("Рахунок з такою назвою вже існує")
        acc_id = self.repo.insert(user_id, name, acc_type, to_minor(balance))
        return self._view(self.repo.get(user_id, acc_id))

    # --- FR-005a ---
    def update(self, user_id, account_id, name, acc_type):
        acc = self.get_owned(user_id, account_id)
        if acc["status"] != "active":
            raise ConflictError("Архівний рахунок редагувати не можна")
        name = self._check_fields(name, acc_type)
        other = self.repo.by_name(user_id, name)
        if other and other["id"] != account_id:
            raise ConflictError("Рахунок з такою назвою вже існує")
        self.repo.update(account_id, name, acc_type)   # баланс не змінюється
        return self._view(self.repo.get(user_id, account_id))

    # --- FR-005b ---
    def archive(self, user_id, account_id):
        self.get_owned(user_id, account_id)
        self.repo.set_status(account_id, "archived")
        return self._view(self.repo.get(user_id, account_id))

    def restore(self, user_id, account_id):
        self.get_owned(user_id, account_id)
        self.repo.set_status(account_id, "active")
        return self._view(self.repo.get(user_id, account_id))

    # --- FR-005c ---
    def delete_if_empty(self, user_id, account_id):
        acc = self.get_owned(user_id, account_id)
        if self.repo.count_operations(account_id) > 0 or acc["initial_balance"] != 0:
            raise ConflictError("Рахунок має операції або ненульовий початковий "
                                "залишок: його можна лише архівувати")
        self.repo.delete(account_id)

    # --- FR-006 ---
    def list_with_total(self, user_id):
        accounts = self.repo.list(user_id)
        active_total = sum(a["current_balance"] for a in accounts
                           if a["status"] == "active")
        return {"accounts": [self._view(a) for a in accounts],
                "total_active": fmt(from_minor(active_total))}
