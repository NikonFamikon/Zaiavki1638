"""Настройки бота.

Заполни BOT_TOKEN и ADMIN_ID перед запуском.
BOT_TOKEN — токен от @BotFather.
ADMIN_ID — Telegram ID главного администратора (число).
Узнать свой ID можно у @userinfobot.
"""

import os

# Токен бота. Впиши сюда, либо задай через переменную окружения BOT_TOKEN.
BOT_TOKEN = os.getenv("BOT_TOKEN", "")

# ID главного администратора. Впиши сюда (числом), либо через ADMIN_ID.
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))

# Путь к файлу базы данных.
DB_PATH = os.getenv("DB_PATH", "requests.db")
