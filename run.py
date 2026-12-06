"""Запуск сервера: python run.py  ->  відкрийте http://127.0.0.1:5000 у браузері."""
from app import create_app
from app.config import Config


class DevConfig(Config):
    DB_PATH = "finance.db"      # дані зберігаються у файлі поруч із проєктом


if __name__ == "__main__":
    print("Сервер запущено. Відкрийте у браузері: http://127.0.0.1:5000  (зупинка: Ctrl+C)")
    create_app(DevConfig).run(host="127.0.0.1", port=5000)
