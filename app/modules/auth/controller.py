"""REST-контролер /api/auth (шар Facade)."""
from flask import Blueprint, g

from ...common.container import services
from ...common.http import body, ok
from .middleware import login_required

bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@bp.post("/register")
def register():
    data = body()
    user = services().auth.register(data.get("name"), data.get("email"),
                                    data.get("password"))
    return ok(user, 201)


@bp.post("/login")
def login():
    data = body()
    return ok(services().auth.login(data.get("email"), data.get("password")))


@bp.post("/logout")
@login_required
def logout():
    services().auth.logout(g.token)
    return ok({"status": "logged_out"})
