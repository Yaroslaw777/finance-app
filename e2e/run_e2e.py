"""Наскрізна перевірка веб-клієнта у справжньому браузері (Playwright + Chromium).

Скрипт сам запускає сервер із тимчасовою БД, проходить основний шлях користувача
(реєстрація, рахунки, операції, бюджет, переказ, пошук, статистика, експорт,
категорії, мобільний вигляд, вихід) і знімає скріншоти в папку e2e/shots.
Запуск: python e2e/run_e2e.py   (потрібно: pip install playwright && playwright install chromium)
"""
import os, subprocess, sys, tempfile, time, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.path.join(ROOT, "e2e", "shots")
os.makedirs(SHOTS, exist_ok=True)
PORT = 5055
_db = os.path.join(tempfile.mkdtemp(), "e2e.db")
_server = subprocess.Popen([sys.executable, "-c",
    "import sys; sys.path.insert(0, %r)\nfrom app import create_app\nfrom app.config import Config\n"
    "class C(Config): DB_PATH = %r\ncreate_app(C).run(port=%d)" % (ROOT, _db, PORT)],
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
for _ in range(50):                       # чекаємо, поки сервер підніметься
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{PORT}/"); break
    except Exception:
        time.sleep(0.2)
try:
    import re, sys, json
    from playwright.sync_api import sync_playwright, expect

    BASE = f"http://127.0.0.1:{PORT}"
    problems = []
    steps = []

    def ok(msg): steps.append(msg); print("✔", msg)

    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 1280, "height": 900}, locale="uk-UA", accept_downloads=True)
        page = ctx.new_page()
        page.on("console", lambda m: problems.append(f"console.{m.type}: {m.text}") if m.type in ("error", "warning") else None)
        page.on("pageerror", lambda e: problems.append(f"pageerror: {e}"))

        page.goto(BASE)
        expect(page.get_by_role("heading", name="Особисті фінанси")).to_be_visible()
        page.screenshot(path=SHOTS + "/01_login.png"); ok("екран входу відкрився")

        # --- валідація на клієнті ---
        page.get_by_role("tab", name="Реєстрація").click()
        page.get_by_label("Ім’я").fill("Ярослав")
        page.get_by_label("E-mail").fill("не-пошта")
        page.get_by_label("Пароль").fill("Passw0rd1")
        page.get_by_role("button", name="Створити обліковий запис").click()
        expect(page.get_by_text("Введіть коректну e-mail адресу").last).to_be_visible(); ok("валідація e-mail")
        page.get_by_label("E-mail").fill("demo@pulyui.ua")
        page.get_by_label("Пароль").fill("short")
        page.get_by_role("button", name="Створити обліковий запис").click()
        expect(page.get_by_text("Пароль: мінімум 8 символів, літери та цифри").last).to_be_visible(); ok("валідація пароля")
        page.get_by_label("Пароль").fill("Passw0rd1")
        page.get_by_role("button", name="Створити обліковий запис").click()
        expect(page.get_by_role("heading", name="Огляд")).to_be_visible(); ok("реєстрація → автоматичний вхід → Огляд")
        page.screenshot(path=SHOTS + "/02_empty_dashboard.png")

        # --- перший рахунок з порожнього екрана ---
        page.get_by_role("button", name="Створити рахунок").click()
        page.get_by_label("Назва").fill("Картка")
        page.get_by_label("Початковий залишок, ₴").fill("5000")
        page.get_by_role("button", name="Зберегти").click()
        expect(page.get_by_text("Рахунок створено").last).to_be_visible(); ok("створено рахунок «Картка» 5000")

        # --- другий рахунок на сторінці «Рахунки» ---
        page.get_by_role("link", name="Рахунки").click()
        page.get_by_role("button", name="+ Новий рахунок").click()
        page.get_by_label("Назва").fill("Готівка")
        page.get_by_label("Тип рахунку").select_option("cash")
        page.get_by_label("Початковий залишок, ₴").fill("500,50")   # кома як десятковий роздільник
        page.get_by_role("button", name="Зберегти").click()
        expect(page.get_by_role("heading", name="Готівка")).to_be_visible(); ok("створено рахунок «Готівка» 500,50 (кома прийнята)")
        page.get_by_role("button", name="+ Новий рахунок").click()
        page.get_by_label("Назва").fill("Картка")
        page.get_by_role("button", name="Зберегти").click()
        expect(page.get_by_text("Рахунок з такою назвою вже існує").last).to_be_visible(); ok("дубль назви рахунку відхилено повідомленням")
        page.get_by_role("button", name="Скасувати").click()

        # --- бюджет ---
        page.get_by_role("link", name="Бюджети").click()
        page.get_by_role("button", name="+ Новий бюджет").click()
        page.get_by_label("Ліміт, ₴").fill("1000")
        page.get_by_role("button", name="Зберегти").click()
        expect(page.get_by_text("Бюджет створено").last).to_be_visible(); ok("створено бюджет «Продукти» 1000")

        # --- швидке додавання витрати: відкрити → сума → категорія (за замовч.) → зберегти ---
        page.get_by_role("link", name="Огляд").click()
        page.get_by_role("button", name="+ Додати операцію").click()
        page.get_by_label("Сума, ₴").fill("700")
        page.get_by_role("button", name="Зберегти").click()
        expect(page.get_by_text("Операцію додано").last).to_be_visible(); ok("витрата 700 додана за 4 дії")
        expect(page.locator(".stat-value").first).to_contain_text("4"); 
        page.get_by_role("button", name="+ Додати операцію").click()
        page.get_by_label("Сума, ₴").fill("150")
        page.get_by_label("Коментар").fill("Аврора")
        page.get_by_role("button", name="Зберегти").click()
        expect(page.get_by_text("Використано 85% бюджету").first).to_be_visible(); ok("85% бюджету → сповіщення на Огляді")
        page.screenshot(path=SHOTS + "/03_dashboard.png", full_page=True)

        # --- від'ємний баланс: підтвердження ---
        page.get_by_role("button", name="+ Додати операцію").click()
        page.get_by_label("Сума, ₴").fill("99999")
        page.get_by_role("button", name="Зберегти").click()
        expect(page.get_by_text("баланс стане від’ємним").last).to_be_visible()
        page.screenshot(path=SHOTS + "/04_negative_confirm.png")
        page.get_by_role("button", name="Скасувати").last.click()
        expect(page.get_by_text("Операцію не збережено").last).to_be_visible(); ok("від'ємний баланс: запит підтвердження, скасування працює")
        page.get_by_role("button", name="Скасувати").click()

        # --- дохід ---
        page.get_by_role("button", name="+ Додати операцію").click()
        page.locator(".seg span", has_text="Дохід").click()
        page.get_by_label("Сума, ₴").fill("12000")
        expect(page.get_by_label("Категорія", exact=True)).to_have_value(re.compile(r"\d+"))
        page.get_by_role("button", name="Зберегти").click()
        expect(page.get_by_text("Операцію додано").last).to_be_visible(); ok("додано дохід 12000 (категорії підлаштувались під тип)")

        # --- переказ ---
        page.get_by_role("link", name="Рахунки").click()
        page.get_by_role("button", name="⇄ Переказ між рахунками").click()
        page.get_by_label("Сума, ₴").fill("1000")
        page.get_by_role("button", name="Зберегти").click()
        expect(page.get_by_text("Переказ виконано").last).to_be_visible(); ok("переказ 1000 між рахунками")
        expect(page.get_by_text("Картка → Готівка").last).to_be_visible()
        page.screenshot(path=SHOTS + "/05_accounts.png", full_page=True)

        # --- операції: пошук і фільтри, редагування ---
        page.get_by_role("link", name="Операції").click()
        page.get_by_label("Пошук у коментарі").fill("АВРОРА")
        page.get_by_role("button", name="Застосувати").click()
        expect(page.get_by_text("Знайдено: 1").last).to_be_visible(); ok("пошук у коментарі без урахування регістру")
        page.get_by_role("button", name="Редагувати").first.click()
        page.get_by_label("Сума, ₴").fill("100")
        page.get_by_role("button", name="Зберегти").click()
        expect(page.get_by_text("Операцію оновлено").last).to_be_visible(); ok("операцію відредаговано (150 → 100)")
        page.get_by_role("button", name="Скинути").click()
        expect(page.get_by_text("Знайдено: 3").last).to_be_visible(); ok("скидання фільтрів: 3 операції")
        page.screenshot(path=SHOTS + "/06_transactions.png", full_page=True)
        page.get_by_role("button", name="Видалити").first.click()
        page.get_by_role("dialog").get_by_role("button", name="Видалити").click()
        expect(page.get_by_text("Операцію видалено").last).to_be_visible(); ok("операцію видалено")

        # --- бюджет оновився ---
        page.get_by_role("link", name="Бюджети").click()
        page.screenshot(path=SHOTS + "/07_budgets.png", full_page=True)
        ok("сторінка бюджетів відкрилась")

        # --- статистика, графіки, експорт ---
        page.get_by_role("link", name="Статистика").click()
        expect(page.locator("svg[aria-label^='Кругова']")).to_be_visible()
        expect(page.locator("svg[aria-label^='Динаміка']")).to_be_visible(); ok("кругова й стовпчикова діаграми намальовано")
        page.screenshot(path=SHOTS + "/08_stats.png", full_page=True)
        with page.expect_download() as d:
            page.get_by_role("button", name="Завантажити CSV").click()
        path = d.value.path(); text = open(path, encoding="utf-8-sig").read()
        assert "Дата;Тип;Категорія" in text and "Аврора" in text, text
        ok(f"експорт CSV завантажено ({d.value.suggested_filename}, {len(text.splitlines())} рядків)")
        with page.expect_download() as d2:
            page.get_by_role("button", name="Завантажити PDF").click()
        assert open(d2.value.path(), "rb").read(4) == b"%PDF"; ok("експорт PDF завантажено")

        # --- категорії: видалення з перенесенням ---
        page.get_by_role("link", name="Категорії").click()
        page.screenshot(path=SHOTS + "/09_categories.png", full_page=True)
        row = page.locator("li.op", has_text="Продукти")
        row.get_by_role("button", name="Видалити").click()
        page.get_by_role("dialog").get_by_role("button", name="Видалити").click()
        expect(page.get_by_text("Оберіть категорію, до якої їх перенести").last).to_be_visible()
        page.get_by_role("button", name="Перенести й видалити").click()
        expect(page.get_by_text("Операції перенесено, категорію видалено").last).to_be_visible(); ok("видалення категорії з перенесенням операцій")

        # --- мобільний вигляд ---
        page.set_viewport_size({"width": 360, "height": 740})
        page.get_by_role("link", name="Огляд").click()
        expect(page.get_by_role("heading", name="Огляд")).to_be_visible()
        for route in ["#/", "#/accounts", "#/transactions", "#/budgets", "#/stats", "#/categories"]:
            page.goto(BASE + "/" + route); page.wait_for_timeout(500)
            w = page.evaluate("[document.documentElement.scrollWidth, window.innerWidth]")
            assert w[0] <= w[1] + 1, f"горизонтальний скрол на {route}: {w}"
            txt = page.inner_text('#view')
            assert 'null' not in txt and 'undefined' not in txt, f"службовий текст на сторінці {route}"
        ok("360 px: горизонтального прокручування немає на жодній сторінці")
        page.goto(BASE + "/#/"); page.wait_for_timeout(500)
        page.screenshot(path=SHOTS + "/10_mobile_dashboard.png")
        page.goto(BASE + "/#/transactions"); page.wait_for_timeout(500)
        page.screenshot(path=SHOTS + "/11_mobile_transactions.png")

        # --- вихід ---
        page.set_viewport_size({"width": 1280, "height": 900})
        page.get_by_role("button", name="Вийти").click()
        expect(page.get_by_role("tab", name="Вхід")).to_be_visible(); ok("вихід → екран входу")
        page.get_by_label("E-mail").fill("demo@pulyui.ua"); page.get_by_label("Пароль").fill("НеВірний1")
        page.get_by_role("button", name="Увійти").click()
        expect(page.get_by_text("Невірний e-mail або пароль").last).to_be_visible(); ok("невірний пароль → повідомлення")
        b.close()

    print("\nПРОБЛЕМИ КОНСОЛІ:", problems if problems else "немає")
    print("Кроків пройдено:", len(steps))
finally:
    _server.terminate()
