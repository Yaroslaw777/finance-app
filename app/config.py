"""Конфігурація застосунку (значення відповідають вимогам SRS)."""
from datetime import datetime


class Config:
    DB_PATH = ":memory:"
    SECRET_KEY = "change-me-in-production"   # у production береться зі змінної оточення
    SESSION_MINUTES = 30      # QA-SEC-004: тайм-аут неактивності 30 хв
    MAX_FAILED_ATTEMPTS = 5   # Security-003: 5 невдалих спроб входу
    LOCK_MINUTES = 15         # блокування облікового запису на 15 хв
    DEFAULT_THRESHOLD = 80    # поріг сповіщення бюджету T за замовчуванням
    MAX_PAGE_SIZE = 100
    CLOCK = staticmethod(datetime.utcnow)   # підміняється в тестах
