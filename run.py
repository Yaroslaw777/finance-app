"""Запуск сервера розробки: python run.py"""
from app import create_app
from app.config import Config


class DevConfig(Config):
    DB_PATH = "finance.db"


if __name__ == "__main__":
    create_app(DevConfig).run(debug=True)
