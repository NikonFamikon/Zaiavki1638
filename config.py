"""Настройки бота.

Значения берутся из переменных окружения (обычно из файла .env).
Если python-dotenv не установлен или файл .env отсутствует,
переменные можно задать напрямую в системе.
"""

import os

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:  # python-dotenv не установлен — читаем только из окружения
    pass


def _int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw == "":
        return default
    return int(raw)


# Токен бота. Задаётся через BOT_TOKEN в .env или в системе.
BOT_TOKEN = os.getenv("BOT_TOKEN", "")

# ID главного администратора. Задаётся через ADMIN_ID в .env или в системе.
ADMIN_ID = _int("ADMIN_ID", 0)

# Путь к файлу базы данных.
DB_PATH = os.getenv("DB_PATH", "requests.db")
