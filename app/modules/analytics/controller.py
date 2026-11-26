"""REST-контролер статистики та звітів."""
from flask import Blueprint, Response, g, request

from ...common.container import services
from ...common.http import ok
from ..auth.middleware import login_required

bp = Blueprint("analytics", __name__, url_prefix="/api")


def _period():
    return request.args.get("start"), request.args.get("end")


@bp.get("/stats/summary")
@login_required
def summary():
    return ok(services().analytics.get_period_summary(g.user_id, *_period()))


@bp.get("/stats/expenses-by-category")
@login_required
def pie():
    return ok({"items": services().analytics.get_expense_pie_data(g.user_id, *_period())})


@bp.get("/stats/dynamics")
@login_required
def dynamics():
    return ok({"items": services().analytics.get_dynamics_data(
        g.user_id, *_period(), request.args.get("step", "day"))})


@bp.get("/reports/export")
@login_required
def export():
    data, fm = services().analytics.export_report(
        g.user_id, *_period(), request.args.get("format", "csv"))
    return Response(data, mimetype=fm.mimetype, headers={
        "Content-Disposition": f"attachment; filename=report.{fm.extension}"})
