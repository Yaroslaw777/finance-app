"""REST-контролер /api/transactions та /api/transfers."""
from flask import Blueprint, g, request

from ...common.container import services
from ...common.http import body, ok
from ..auth.middleware import login_required

bp = Blueprint("transactions", __name__, url_prefix="/api")

FILTER_KEYS = ("date_from", "date_to", "account_id", "category_id", "type",
               "min_amount", "max_amount", "q")


@bp.post("/transactions")
@login_required
def create_transaction():
    data = body()
    tx, created = services().transactions.create_transaction(
        g.user_id, data, confirm_negative=bool(data.get("confirm_negative")))
    # 201 — створено; 200 — повторний запит з тим самим UUID (ідемпотентність)
    return ok(tx, 201 if created else 200)


@bp.get("/transactions")
@login_required
def search_transactions():
    filters = {k: request.args.get(k) for k in FILTER_KEYS if request.args.get(k)}
    for k in ("account_id", "category_id"):
        if k in filters:
            filters[k] = int(filters[k])
    return ok(services().transactions.search_paginated(
        g.user_id, filters, request.args.get("page", 1),
        request.args.get("page_size", 20)))


@bp.put("/transactions/<int:tx_id>")
@login_required
def update_transaction(tx_id):
    data = body()
    return ok(services().transactions.update_transaction(
        g.user_id, tx_id, data, confirm_negative=bool(data.get("confirm_negative"))))


@bp.delete("/transactions/<int:tx_id>")
@login_required
def delete_transaction(tx_id):
    services().transactions.delete_transaction(g.user_id, tx_id)
    return ok({"status": "deleted"})


@bp.get("/transfers")
@login_required
def list_transfers():
    return ok({"transfers": services().transactions.list_transfers(g.user_id)})


@bp.post("/transfers")
@login_required
def create_transfer():
    return ok(services().transactions.create_transfer(g.user_id, body()), 201)


@bp.put("/transfers/<int:transfer_id>")
@login_required
def update_transfer(transfer_id):
    return ok(services().transactions.update_transfer(g.user_id, transfer_id, body()))


@bp.delete("/transfers/<int:transfer_id>")
@login_required
def delete_transfer(transfer_id):
    services().transactions.delete_transfer(g.user_id, transfer_id)
    return ok({"status": "deleted"})
