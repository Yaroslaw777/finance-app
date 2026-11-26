"""REST-контролер /api/categories."""
from flask import Blueprint, g, request

from ...common.container import services
from ...common.http import body, ok
from ..auth.middleware import login_required

bp = Blueprint("categories", __name__, url_prefix="/api/categories")


@bp.get("")
@login_required
def list_categories():
    return ok({"categories": services().categories.list(g.user_id)})


@bp.post("")
@login_required
def create_category():
    d = body()
    return ok(services().categories.create(g.user_id, d.get("name"), d.get("type")), 201)


@bp.patch("/<int:category_id>")
@login_required
def rename_category(category_id):
    return ok(services().categories.rename(g.user_id, category_id, body().get("name")))


@bp.delete("/<int:category_id>")
@login_required
def delete_category(category_id):
    repl = request.args.get("replacement_id", type=int)
    services().categories.delete_with_reassign(g.user_id, category_id, repl)
    return ok({"status": "deleted"})
