"""Клавиатуры бота."""

from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

from checklist import LOCATIONS


def main_menu_kb() -> InlineKeyboardMarkup:
    """Главное меню после /start."""
    builder = InlineKeyboardBuilder()
    builder.button(text="🆕 Новая заявка", callback_data="new_request")
    builder.button(text="📋 Прошлые заявки", callback_data="past_requests")
    builder.adjust(1)
    return builder.as_markup()


def location_kb() -> InlineKeyboardMarkup:
    """Выбор точки кофейни."""
    builder = InlineKeyboardBuilder()
    for loc in LOCATIONS:
        builder.button(text=loc, callback_data=f"location:{loc}")
    builder.button(text="↩️ Назад", callback_data="back:main")
    builder.adjust(3, 1)
    return builder.as_markup()


def yes_no_kb(prefix: str) -> InlineKeyboardMarkup:
    """Кнопки Да / Нет с префиксом callback."""
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Да", callback_data=f"{prefix}:yes")
    builder.button(text="❌ Нет", callback_data=f"{prefix}:no")
    builder.adjust(2)
    return builder.as_markup()


def yes_no_back_kb(prefix: str) -> InlineKeyboardMarkup:
    """Кнопки Да / Нет + «Назад» для пороговых вопросов."""
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Да", callback_data=f"{prefix}:yes")
    builder.button(text="❌ Нет", callback_data=f"{prefix}:no")
    builder.button(text="↩️ Назад", callback_data=f"{prefix}:back")
    builder.adjust(2, 1)
    return builder.as_markup()


def back_kb(callback: str = "back:main") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="↩️ Назад", callback_data=callback)
    return builder.as_markup()


def free_kb() -> InlineKeyboardMarkup:
    """Кнопки для свободных вопросов: «Назад» и «Всё есть»."""
    builder = InlineKeyboardBuilder()
    builder.button(text="↩️ Назад", callback_data="free:back")
    builder.button(text="✅ Всё есть", callback_data="free:all_exist")
    builder.adjust(1, 1)
    return builder.as_markup()


def confirm_kb() -> InlineKeyboardMarkup:
    """Кнопки подтверждения заявки: редактировать или отправить."""
    builder = InlineKeyboardBuilder()
    builder.button(text="✏️ Вернуться к редактированию", callback_data="confirm:edit")
    builder.button(text="📤 Отправить заявку", callback_data="confirm:send")
    builder.adjust(1)
    return builder.as_markup()
