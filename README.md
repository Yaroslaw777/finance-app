# Система особистого фінансового обліку (ЛР №4)

Веб-застосунок за архітектурою з ЛР №2 і ЛР №3: серверна частина (REST API,
7 модулів, шари Controller → Service → Repository, шина подій Observer) та
веб-клієнт (адаптивний SPA на чистому HTML/CSS/JavaScript, 360–1920 px).

## Запуск
    pip install -r requirements.txt
    python run.py                    # сервер: http://127.0.0.1:5000
Далі відкрийте http://127.0.0.1:5000 у браузері, зареєструйтесь і працюйте.

## Перевірка
    python -m unittest discover -v   # 32 модульні та інтеграційні тести API
    python demo.py                   # демонстраційний сценарій через API
    python metrics.py                # LOC та цикломатична складність
    python e2e/run_e2e.py            # (необов'язково) наскрізна перевірка у браузері,
                                     # потрібен: pip install playwright && playwright install chromium

## Структура
    app/common/      помилки, гроші (Decimal), шина подій
    app/db.py        схема БД і ACID-транзакції
    app/modules/     auth, accounts, categories, transactions,
                     budgets, analytics, audit
    app/__init__.py  збірка залежностей, підписки на події, роздача веб-клієнта
    web/             веб-клієнт: index.html, css/style.css, js/*.js
    tests/           модульні та інтеграційні тести
    e2e/             наскрізна перевірка інтерфейсу у браузері

## Гілки (Git Flow)
main — стабільні релізи, develop — інтеграція, feature/* — робота учасників.
