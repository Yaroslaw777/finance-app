"""Точка збірки застосунку: створення об'єктів, зв'язування модулів, підписки.

Тут програмно задаються зв'язки між модулями системи (див. ЛР2, рис. 2):
  Controller -> Service -> Repository -> Database,
  TransactionService --EventPublisher--> BudgetService, AuditLogService.
"""
from pathlib import Path
from types import SimpleNamespace

from flask import Flask, jsonify, send_from_directory

from .common.errors import AppError
from .common.events import EventPublisher
from .config import Config
from .db import Database
from .modules.accounts import controller as accounts_ctl
from .modules.accounts.repository import AccountRepository
from .modules.accounts.service import AccountService
from .modules.analytics import controller as analytics_ctl
from .modules.analytics.repository import AnalyticsRepository
from .modules.analytics.service import AnalyticsReportService
from .modules.audit.repository import EventLogRepository
from .modules.audit.service import AuditLogService
from .modules.auth import controller as auth_ctl
from .modules.auth.repository import UserRepository
from .modules.auth.service import AuthService, TokenManager
from .modules.budgets import controller as budgets_ctl
from .modules.budgets.repository import BudgetRepository
from .modules.budgets.service import BudgetService
from .modules.categories import controller as categories_ctl
from .modules.categories.repository import CategoryRepository
from .modules.categories.service import CategoryService
from .modules.transactions import controller as tx_ctl
from .modules.transactions.repository import TransactionRepository
from .modules.transactions.service import TransactionService


# Каталог із файлами веб-клієнта (HTML/CSS/JS), які роздає сам сервер
WEB_DIR = Path(__file__).resolve().parent.parent / "web"


def build_services(config):
    """Складання графа залежностей (Dependency Injection вручну)."""
    db = Database(config.DB_PATH)
    publisher = EventPublisher()

    # --- репозиторії (шар доступу до даних) ---
    user_repo, acc_repo = UserRepository(db), AccountRepository(db)
    cat_repo, tx_repo = CategoryRepository(db), TransactionRepository(db)
    bud_repo, log_repo = BudgetRepository(db), EventLogRepository(db)

    # --- сервіси (бізнес-логіка) ---
    audit = AuditLogService(log_repo, config.CLOCK)
    categories = CategoryService(db, cat_repo, tx_repo, bud_repo)
    tokens = TokenManager(config.SECRET_KEY, config.SESSION_MINUTES, config.CLOCK)
    auth = AuthService(user_repo, tokens, audit, config, categories.seed_defaults)
    accounts = AccountService(acc_repo)
    transactions = TransactionService(db, tx_repo, acc_repo, cat_repo, publisher, config)
    budgets = BudgetService(bud_repo, cat_repo, config)
    analytics = AnalyticsReportService(AnalyticsRepository(db), tx_repo, cat_repo)

    # --- підписки на події транзакцій (Observer) ---
    publisher.subscribe(budgets)
    publisher.subscribe(audit)

    return SimpleNamespace(db=db, auth=auth, accounts=accounts, categories=categories,
                           transactions=transactions, budgets=budgets,
                           analytics=analytics, audit=audit)


def create_app(config=Config):
    app = Flask(__name__, static_folder=str(WEB_DIR), static_url_path="/web")
    app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0      # без кешу під час розробки
    app.extensions["services"] = build_services(config)

    for module in (auth_ctl, accounts_ctl, categories_ctl, tx_ctl,
                   budgets_ctl, analytics_ctl):
        app.register_blueprint(module.bp)

    @app.get("/")
    def index():
        """Єдина сторінка веб-клієнта (SPA); далі працює JavaScript + REST API."""
        return send_from_directory(WEB_DIR, "index.html")

    @app.after_request
    def security_headers(resp):
        """Базові заголовки безпеки (QA-SEC): лише власні ресурси, без вбудованих скриптів."""
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; object-src 'none'; "
            "base-uri 'self'; frame-ancestors 'none'")
        return resp

    @app.errorhandler(AppError)
    def handle_app_error(err):
        """Єдиний формат помилок: {error: {code, message}} + відповідний HTTP-код."""
        return jsonify({"error": {"code": err.code, "message": err.message}}), err.status

    @app.errorhandler(404)
    def handle_404(_):
        return jsonify({"error": {"code": "not_found", "message": "Ресурс не знайдено"}}), 404

    return app
