"""BudgetModule: бюджети, відстеження виконання, сповіщення (FR-014 – FR-016).

Підписується на події TransactionModule (IEventListener) і самостійно
перераховує використану суму.
"""
from decimal import Decimal

from ...common.errors import ConflictError, NotFoundError, ValidationError
from ...common.money import from_minor, fmt, parse_amount, to_minor
from ..transactions.service import parse_date

RANK = {"normal": 0, "warning": 1, "exceeded": 2}


class BudgetService:
    def __init__(self, repo, category_repo, config):
        self.repo, self.category_repo, self.cfg = repo, category_repo, config

    # ---- стан бюджету: U < T норма; T <= U <= 100 наближення; U > 100 перевищено ----
    @staticmethod
    def state_of(used_minor, limit_minor, threshold):
        u = Decimal(used_minor) * 100 / Decimal(limit_minor)
        if u > 100:
            return "exceeded", u
        if u >= threshold:
            return "warning", u
        return "normal", u

    def _progress(self, b):
        used = self.repo.spent(b["user_id"], b["category_id"],
                               b["period_start"], b["period_end"])
        state, percent = self.state_of(used, b["limit_amount"], b["threshold"])
        return {"id": b["id"], "category_id": b["category_id"],
                "period_start": b["period_start"], "period_end": b["period_end"],
                "limit": fmt(from_minor(b["limit_amount"])),
                "used": fmt(from_minor(used)),
                "remaining": fmt(from_minor(b["limit_amount"] - used)),
                "percent": f"{percent:.1f}", "threshold": b["threshold"],
                "state": state}

    def _validate(self, user_id, category_id, start, end, limit, threshold, exclude=None):
        cat = self.category_repo.get(user_id, category_id)
        if not cat:
            raise NotFoundError("Категорію не знайдено")
        if cat["type"] != "expense":
            raise ValidationError("Бюджет можна встановити лише на категорію витрат")
        start, end = parse_date(start), parse_date(end)
        if start > end:
            raise ValidationError("Початок періоду має бути не пізніше за кінець")
        limit_minor = to_minor(parse_amount(limit))
        threshold = int(threshold if threshold is not None else self.cfg.DEFAULT_THRESHOLD)
        if not 1 <= threshold <= 100:
            raise ValidationError("Поріг сповіщення: від 1 до 100 %")
        if self.repo.overlapping(user_id, category_id, start, end, exclude):
            raise ConflictError("Період перетинається з існуючим бюджетом категорії")
        return start, end, limit_minor, threshold

    # ---- FR-014 / FR-014b ----
    def create(self, user_id, category_id, start, end, limit, threshold=None):
        start, end, lim, thr = self._validate(user_id, category_id, start, end,
                                              limit, threshold)
        b_id = self.repo.insert(user_id, category_id, start, end, lim, thr)
        return self._progress(self.repo.get(user_id, b_id))

    def update(self, user_id, budget_id, start, end, limit, threshold=None):
        b = self.repo.get(user_id, budget_id)
        if not b:
            raise NotFoundError("Бюджет не знайдено")
        start, end, lim, thr = self._validate(user_id, b["category_id"], start, end,
                                              limit, threshold, exclude=budget_id)
        self.repo.update(budget_id, start, end, lim, thr)
        return self._progress(self.repo.get(user_id, budget_id))

    def delete(self, user_id, budget_id):
        if not self.repo.get(user_id, budget_id):
            raise NotFoundError("Бюджет не знайдено")
        self.repo.delete(budget_id)

    # ---- FR-015 ----
    def list_progress(self, user_id):
        return [self._progress(b) for b in self.repo.list(user_id)]

    def notifications(self, user_id):
        return self.repo.notifications(user_id)

    # ---- FR-016: реакція на подію транзакції (патерн Observer) ----
    def on_transaction_changed(self, event):
        if event.tx_type != "expense":
            return
        for b in self.repo.active_for(event.user_id, event.category_id, event.date):
            state, percent = self.state_of(
                self.repo.spent(b["user_id"], b["category_id"],
                                b["period_start"], b["period_end"]),
                b["limit_amount"], b["threshold"])
            # сповіщаємо лише при переході на вищий рівень: без дублікатів
            if RANK[state] > RANK[b["last_state"]]:
                text = ("Бюджет перевищено" if state == "exceeded"
                        else f"Використано {percent:.0f}% бюджету (поріг {b['threshold']}%)")
                self.repo.add_notification(
                    b["user_id"], b["id"], state, text,
                    self.cfg.CLOCK().isoformat(timespec="seconds"))
            self.repo.set_state(b["id"], state)

    def check_thresholds(self, user_id):
        """Допоміжний перерахунок усіх бюджетів користувача."""
        return self.list_progress(user_id)
