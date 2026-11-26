"""AnalyticsReportModule: статистика, графіки, звіти (FR-017 – FR-021)."""
from datetime import date as date_cls

from ...common.errors import ValidationError
from ...common.money import from_minor, fmt
from ..transactions.service import parse_date
from .formatters import FORMATTERS


class AnalyticsReportService:
    def __init__(self, repo, tx_repo, category_repo):
        self.repo, self.tx_repo, self.category_repo = repo, tx_repo, category_repo

    @staticmethod
    def _period(start, end):
        start, end = parse_date(start), parse_date(end)
        if start > end:
            raise ValidationError("Початок періоду має бути не пізніше за кінець")
        days = (date_cls.fromisoformat(end) - date_cls.fromisoformat(start)).days + 1
        return start, end, days

    # ---- FR-017 ----
    def get_period_summary(self, user_id, start, end):
        start, end, days = self._period(start, end)
        t = self.repo.totals(user_id, start, end)
        income, expense = t.get("income", 0), t.get("expense", 0)
        top = self.repo.by_category(user_id, start, end)[:5]
        return {"period": [start, end],
                "income": fmt(from_minor(income)), "expense": fmt(from_minor(expense)),
                "net": fmt(from_minor(income - expense)),
                "avg_daily_expense": fmt(from_minor(expense) / days),
                "top_expense_categories": [
                    {"name": c["name"], "total": fmt(from_minor(c["total"]))} for c in top]}

    # ---- FR-018 ----
    def get_expense_pie_data(self, user_id, start, end):
        start, end, _ = self._period(start, end)
        rows = self.repo.by_category(user_id, start, end)
        total = sum(r["total"] for r in rows) or 1
        return [{"name": r["name"], "total": fmt(from_minor(r["total"])),
                 "share": f"{r['total'] * 100 / total:.1f}"} for r in rows]

    # ---- FR-019 ----
    def get_dynamics_data(self, user_id, start, end, step="day"):
        if step not in ("day", "week", "month"):
            raise ValidationError("Крок: day, week або month")
        start, end, _ = self._period(start, end)
        out = {}
        for r in self.repo.dynamics(user_id, start, end, step):
            out.setdefault(r["bucket"], {"bucket": r["bucket"], "income": "0.00",
                                         "expense": "0.00"})[r["type"]] = fmt(from_minor(r["total"]))
        return list(out.values())

    # ---- FR-020 / FR-021 ----
    def export_report(self, user_id, start, end, fmt_name):
        formatter = FORMATTERS.get(fmt_name)
        if not formatter:
            raise ValidationError("Формат експорту: csv або pdf")
        start, end, _ = self._period(start, end)
        cats = {c["id"]: c["name"] for c in self.category_repo.list(user_id)}
        flt = {"date_from": start, "date_to": end}
        rows = ([r["date"], "Дохід" if r["type"] == "income" else "Витрата",
                 cats.get(r["category_id"], ""), fmt(from_minor(r["amount"])),
                 r["comment"]] for r in self.tx_repo.iterate(user_id, flt))
        data = formatter.render(["Дата", "Тип", "Категорія", "Сума, UAH", "Коментар"], rows)
        return data, formatter
