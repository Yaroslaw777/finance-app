"""Middleware авторизації: перевіряє токен і передає user_id у контролер."""
from functools import wraps

from flask import g, request

from ...common.container import services
from ...common.errors import AuthError


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            raise AuthError("Потрібна авторизація")
        token = header[7:]
        g.token = token
        g.user_id = services().auth.validate_token(token)
        return view(*args, **kwargs)
    return wrapper
