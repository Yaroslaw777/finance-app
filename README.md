# Система особистого фінансового обліку (ЛР №4)

Серверна частина (REST API) за архітектурою з ЛР №2: 7 модулів, шари
Controller → Service → Repository, шина подій (Observer).

## Запуск
    pip install -r requirements.txt
    python run.py              # сервер розробки http://127.0.0.1:5000
    python -m unittest discover -v   # 32 модульні тести
    python demo.py             # демонстраційний сценарій
    python metrics.py          # LOC та цикломатична складність

## Структура
    app/common/      помилки, гроші (Decimal), шина подій
    app/db.py        схема БД і ACID-транзакції
    app/modules/     auth, accounts, categories, transactions,
                     budgets, analytics, audit
    app/__init__.py  збірка залежностей та підписок на події
    tests/           модульні та інтеграційні тести

## Гілки (Git Flow)
main — стабільні релізи, develop — інтеграція, feature/* — робота учасників.
