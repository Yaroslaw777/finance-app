"""Доступ контролерів до сервісів (простий контейнер залежностей)."""
from flask import current_app


def services():
    return current_app.extensions["services"]
