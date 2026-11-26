"""REST-контролер /api/budgets та /api/notifications."""
from flask import Blueprint, g

from ...common.container import services
from ...common.http import body, ok
from ..auth.middleware import login_required

bp = Blueprint("budgets", __name__, url_prefix="/api")


@bp.get("/budgets")
@login_required
def list_budgets():
    return ok({"budgets": services().budgets.list_progress(g.user_id)})


@bp.post("/budgets")
@login_required
def create_budget():
    d = body()
    return ok(services().budgets.create(
        g.user_id, d.get("category_id"), d.get("period_start"),
        d.get("period_end"), d.get("limit"), d.get("threshold")), 201)


@bp.put("/budgets/<int:budget_id>")
@login_required
def update_budget(budget_id):
    d = body()
    return ok(services().budgets.update(
        g.user_id, budget_id, d.get("period_start"), d.get("period_end"),
        d.get("limit"), d.get("threshold")))


@bp.delete("/budgets/<int:budget_id>")
@login_required
def delete_budget(budget_id):
    services().budgets.delete(g.user_id, budget_id)
    return ok({"status": "deleted"})


@bp.get("/notifications")
@login_required
def notifications():
    return ok({"notifications": services().budgets.notifications(g.user_id)})
