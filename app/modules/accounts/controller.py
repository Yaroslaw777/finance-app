"""REST-контролер /api/accounts."""
from flask import Blueprint, g

from ...common.container import services
from ...common.http import body, ok
from ..auth.middleware import login_required

bp = Blueprint("accounts", __name__, url_prefix="/api/accounts")


@bp.get("")
@login_required
def list_accounts():
    return ok(services().accounts.list_with_total(g.user_id))


@bp.post("")
@login_required
def create_account():
    d = body()
    return ok(services().accounts.create(g.user_id, d.get("name"), d.get("type"),
                                         d.get("initial_balance", "0")), 201)


@bp.patch("/<int:account_id>")
@login_required
def update_account(account_id):
    d = body()
    return ok(services().accounts.update(g.user_id, account_id,
                                         d.get("name"), d.get("type")))


@bp.post("/<int:account_id>/archive")
@login_required
def archive_account(account_id):
    return ok(services().accounts.archive(g.user_id, account_id))


@bp.post("/<int:account_id>/restore")
@login_required
def restore_account(account_id):
    return ok(services().accounts.restore(g.user_id, account_id))


@bp.delete("/<int:account_id>")
@login_required
def delete_account(account_id):
    services().accounts.delete_if_empty(g.user_id, account_id)
    return ok({"status": "deleted"})
