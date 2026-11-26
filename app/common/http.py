"""Допоміжні функції контролерів: розбір JSON та формування відповідей."""
from flask import jsonify, request

from .errors import ValidationError


def body():
    """Повертає JSON-тіло запиту або кидає ValidationError."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValidationError("Тіло запиту має бути JSON-об'єктом")
    return data


def ok(payload, status=200):
    return jsonify(payload), status
