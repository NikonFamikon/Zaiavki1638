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

# ID чата (группы), куда отправляются заявки.
# Задаётся через CHAT_ID в .env или в системе.
# Для групп и супергрупп ID отрицательный (например, -1001234567890).
CHAT_ID = _int("CHAT_ID", 0)

# Путь к файлу базы данных.
# По умолчанию используем /app/data (постоянный volume на Bothost),
# чтобы данные не стирались при пересборке. Если переменная DATA_DIR
# задана платформой — берём её. Локально можно переопределить через DB_PATH.
def _default_db_path() -> str:
    data_dir = os.getenv("DATA_DIR")
    if data_dir:
        return os.path.join(data_dir, "requests.db")
    # На Bothost постоянная папка — /app/data; локально используем корень.
    return os.path.join(os.getenv("DATA_DIR", "/app/data"), "requests.db")


DB_PATH = os.getenv("DB_PATH", _default_db_path())
