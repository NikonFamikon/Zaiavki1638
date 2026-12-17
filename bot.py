"""Основной файл Telegram-бота для заявок кофейни."""

import asyncio
import logging
from datetime import datetime

from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    CallbackQuery,
    Message,
)

import config
import db
from checklist import (
    LOCATIONS,
    get_threshold_items,
    get_free_items,
)
from keyboards import (
    admin_menu_kb,
    back_kb,
    location_kb,
    main_menu_kb,
    yes_no_kb,
    yes_no_back_kb,
)
from states import AdminFlow, RequestFlow

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

router = Router()


# --------------------------------------------------------------------------- #
# Вспомогательные функции
# --------------------------------------------------------------------------- #

def full_name(msg: Message) -> str:
    parts = [msg.from_user.first_name, msg.from_user.last_name]
    return " ".join(p for p in parts if p)


def ensure_admin_seed() -> None:
    """Добавляет главного админа из config, если он ещё не в БД."""
    if config.ADMIN_ID and not db.is_admin(config.ADMIN_ID):
        db.add_admin(config.ADMIN_ID, None, "Главный администратор")
        logger.info("Главный админ добавлен: %s", config.ADMIN_ID)


async def send_to_admins(bot: Bot, text: str) -> None:
    """Отправляет текст всем админам в личные сообщения."""
    for admin in db.list_admins():
        try:
            await bot.send_message(admin["user_id"], text)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Не удалось отправить админу %s: %s",
                           admin["user_id"], exc)


# --------------------------------------------------------------------------- #
# Старт и главное меню
# --------------------------------------------------------------------------- #

@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    ensure_admin_seed()
    text = (
        "☕️ Привет! Я помогу составить заявку на продукты и расходники "
        "в конце смены.\n\n"
        "Выбери действие:"
    )
    await message.answer(text, reply_markup=main_menu_kb())


async def cb_back_main(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text(
        "☕️ Главное меню. Выбери действие:",
        reply_markup=main_menu_kb(),
    )
    await callback.answer()


async def cb_new_request(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(RequestFlow.choosing_location)
    await callback.message.edit_text(
        "📍 Выбери точку кофейни, для которой составляем заявку:",
        reply_markup=location_kb(),
    )
    await callback.answer()


async def cb_location(callback: CallbackQuery, state: FSMContext) -> None:
    location = callback.data.split(":", 1)[1]
    if location not in LOCATIONS:
        await callback.answer("Неизвестная точка", show_alert=True)
        return
    await state.update_data(location=location)
    await state.set_state(RequestFlow.asking_event)
    await callback.message.edit_text(
        f"📍 Точка: <b>{location}</b>\n\n"
        "🎉 Планируется ли мероприятие завтра?",
        reply_markup=yes_no_kb("event"),
    )
    await callback.answer()


async def cb_event(callback: CallbackQuery, state: FSMContext) -> None:
    answer = callback.data.split(":", 1)[1]
    event_tomorrow = answer == "yes"
    await state.update_data(event_tomorrow=event_tomorrow)
    await state.update_data(threshold_index=0)
    await state.update_data(answers={})

    await callback.message.edit_text(
        "Отлично! Теперь пройдём по чеклисту остатков. 🧾"
    )
    await ask_next_threshold(callback.message, state, edit=False)
    await callback.answer()


# --------------------------------------------------------------------------- #
# Пороговые вопросы
# --------------------------------------------------------------------------- #

async def ask_next_threshold(message: Message, state: FSMContext, edit: bool = True) -> None:
    data = await state.get_data()
    location = data.get("location", "ГК")
    threshold_items = get_threshold_items(location)
    idx = data.get("threshold_index", 0)

    if idx >= len(threshold_items):
        # Все пороговые вопросы пройдены — переходим к свободным.
        await state.update_data(free_index=0)
        await state.set_state(RequestFlow.asking_free)
        await ask_next_free(message, state)
        return

    key, label, unit, thr_event, thr_no = threshold_items[idx]
    threshold = thr_event if data.get("event_tomorrow") else thr_no
    await state.update_data(current_threshold=key)
    await state.set_state(RequestFlow.asking_threshold)

    text = f"{label}: больше <b>{threshold} {unit}</b>?"
    kb = yes_no_back_kb("thr")
    if edit:
        await message.edit_text(text, reply_markup=kb)
    else:
        await message.answer(text, reply_markup=kb)


async def cb_threshold(callback: CallbackQuery, state: FSMContext) -> None:
    answer = callback.data.split(":", 1)[1]
    data = await state.get_data()
    location = data.get("location", "ГК")
    threshold_items = get_threshold_items(location)
    idx = data.get("threshold_index", 0)
    key, label, unit, _, _ = threshold_items[idx]

    if answer == "yes":
        # Хватает — ничего не записываем, идём дальше.
        await state.update_data(threshold_index=idx + 1)
        await ask_next_threshold(callback.message, state)
        await callback.answer()
        return

    # Не хватает — спрашиваем остаток.
    await state.set_state(RequestFlow.waiting_threshold_amount)
    await callback.message.edit_text(
        f"Сколько {label.lower()} осталось? "
        f"(например: «15 {unit}» или просто число)",
        reply_markup=back_kb("thr:back_amount"),
    )
    await callback.answer()


@router.message(RequestFlow.waiting_threshold_amount)
async def msg_threshold_amount(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    location = data.get("location", "ГК")
    threshold_items = get_threshold_items(location)
    idx = data.get("threshold_index", 0)
    key, label, unit, _, _ = threshold_items[idx]
    answers = data.get("answers", {})

    value = message.text.strip()
    answers[key] = f"{label}: {value} {unit}" if unit else f"{label}: {value}"
    await state.update_data(answers=answers)

    await state.update_data(threshold_index=idx + 1)
    # После текстового ответа отправляем НОВОЕ сообщение (не редактируем).
    await ask_next_threshold(message, state, edit=False)


async def cb_threshold_back(callback: CallbackQuery, state: FSMContext) -> None:
    """Кнопка «Назад» на пороговом вопросе — вернуться к предыдущему."""
    data = await state.get_data()
    idx = data.get("threshold_index", 0)

    if idx <= 0:
        # Мы на первом пороговом вопросе — возвращаемся к вопросу о мероприятии.
        await state.set_state(RequestFlow.asking_event)
        await callback.message.edit_text(
            "🎉 Планируется ли мероприятие завтра?",
            reply_markup=yes_no_kb("event"),
        )
        await callback.answer()
        return

    # Возврат на предыдущий пороговый вопрос.
    await state.update_data(threshold_index=idx - 1)
    await state.set_state(RequestFlow.asking_threshold)
    await ask_next_threshold(callback.message, state, edit=True)
    await callback.answer()


async def cb_threshold_back_amount(callback: CallbackQuery, state: FSMContext) -> None:
    """Кнопка «Назад» на экране ввода остатка — вернуться к текущему вопросу."""
    await state.set_state(RequestFlow.asking_threshold)
    await ask_next_threshold(callback.message, state, edit=True)
    await callback.answer()


# --------------------------------------------------------------------------- #
# Свободные (текстовые) вопросы
# --------------------------------------------------------------------------- #

async def ask_next_free(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    location = data.get("location", "ГК")
    free_items = get_free_items(location)
    idx = data.get("free_index", 0)

    if idx >= len(free_items):
        await finish_request(message, state)
        return

    key, category, question = free_items[idx]
    await state.update_data(current_free=key)
    await state.set_state(RequestFlow.asking_free)

    await message.answer(
        f"🧾 <b>{question}</b>\n\n"
        f"<i>Категория: {category}</i>",
        reply_markup=back_kb("free:back"),
    )


async def cb_free_skip(callback: CallbackQuery, state: FSMContext) -> None:
    # Пропустить текущий свободный вопрос (оставить «—»).
    await _advance_free(callback.message, state, skip=True)
    await callback.answer()


async def cb_free_back(callback: CallbackQuery, state: FSMContext) -> None:
    """Кнопка «Назад» на свободном вопросе — вернуться к предыдущему."""
    data = await state.get_data()
    idx = data.get("free_index", 0)

    if idx <= 0:
        # Мы на первом свободном вопросе — возвращаемся к последнему пороговому.
        location = data.get("location", "ГК")
        threshold_items = get_threshold_items(location)
        await state.update_data(threshold_index=len(threshold_items) - 1)
        await state.set_state(RequestFlow.asking_threshold)
        await ask_next_threshold(callback.message, state, edit=True)
        await callback.answer()
        return

    # Возврат на предыдущий свободный вопрос.
    await state.update_data(free_index=idx - 1)
    await state.set_state(RequestFlow.asking_free)
    await ask_next_free(callback.message, state)
    await callback.answer()


@router.message(RequestFlow.asking_free)
async def msg_free(message: Message, state: FSMContext) -> None:
    await _advance_free(message, state, skip=False)


async def _advance_free(message: Message, state: FSMContext, skip: bool) -> None:
    data = await state.get_data()
    key = data.get("current_free")
    answers = data.get("answers", {})

    if skip:
        answers[key] = "—"
    else:
        answers[key] = message.text.strip()

    await state.update_data(answers=answers)
    idx = data.get("free_index", 0) + 1
    await state.update_data(free_index=idx)
    await ask_next_free(message, state)


# --------------------------------------------------------------------------- #
# Формирование и отправка финальной заявки
# --------------------------------------------------------------------------- #

async def finish_request(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    answers: dict = data.get("answers", {})

    location = data.get("location", "?")
    event_tomorrow = data.get("event_tomorrow", False)
    threshold_items = get_threshold_items(location)
    free_items = get_free_items(location)
    now = datetime.now()

    lines = []
    lines.append("📦 <b>ЗАЯВКА НА КОНЕЦ СМЕНЫ</b>")
    lines.append("")
    lines.append(f"📅 <b>Дата:</b> {now.strftime('%d.%m.%Y')}")
    lines.append(f"📍 <b>Точка:</b> {location}")
    lines.append(
        f"🎉 <b>Мероприятие завтра:</b> "
        f"{'Да ✅' if event_tomorrow else 'Нет ❌'}"
    )
    lines.append("")

    # Пороговые пункты.
    for key, label, unit, _, _ in threshold_items:
        value = answers.get(key)
        if value:
            lines.append(f"• {value}")
        else:
            lines.append(f"• {label}: достаточно ✅")

    lines.append("")

    # Свободные пункты с категориями.
    for key, category, _ in free_items:
        value = answers.get(key, "—")
        lines.append(f"• <b>{category}:</b> {value}")

    lines.append("")
    lines.append(f"👤 <i>Заявку составил: {full_name(message)}</i>")

    text = "\n".join(lines)

    # Сохраняем в БД.
    db.add_request(
        location=location,
        event_tomorrow=event_tomorrow,
        author_id=message.from_user.id,
        author_name=full_name(message),
        content=text,
    )

    # Показываем пользователю итог.
    await message.answer("✅ Заявка собрана! Вот что отправится админам:")
    await message.answer(text)

    # Отправляем всем админам.
    await send_to_admins(message.bot, text)

    await message.answer(
        "Готово! Заявка отправлена. 🎉",
        reply_markup=main_menu_kb(),
    )
    await state.clear()


# --------------------------------------------------------------------------- #
# Прошлые заявки
# --------------------------------------------------------------------------- #

async def cb_past_requests(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    requests = db.list_requests(limit=15)

    if not requests:
        await callback.message.edit_text(
            "📋 Пока нет ни одной заявки.",
            reply_markup=main_menu_kb(),
        )
        await callback.answer()
        return

    lines = ["📋 <b>Последние заявки:</b>", ""]
    for r in requests:
        dt = datetime.fromisoformat(r["created_at"])
        lines.append(
            f"• {dt.strftime('%d.%m.%Y %H:%M')} — <b>{r['location']}</b> "
            f"(от {r['author_name'] or r['author_id']})"
        )

    # Добавляем кнопку «показать текст» для последней заявки не делаем —
    # просто показываем список. Для деталей можно дописать отдельно.
    await callback.message.edit_text("\n".join(lines), reply_markup=main_menu_kb())
    await callback.answer()


# --------------------------------------------------------------------------- #
# Админ-настройки
# --------------------------------------------------------------------------- #

async def cb_admin_settings(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    user_id = callback.from_user.id
    if not db.is_admin(user_id):
        await callback.answer("Доступ только для администраторов", show_alert=True)
        return

    await callback.message.edit_text(
        "⚙️ <b>Админ-настройки</b>\n\n"
        "Здесь можно управлять списком тех, кому приходят заявки.",
        reply_markup=admin_menu_kb(),
    )
    await callback.answer()


async def cb_admin_list(callback: CallbackQuery) -> None:
    admins = db.list_admins()
    if not admins:
        await callback.message.edit_text(
            "Список админов пуст.",
            reply_markup=admin_menu_kb(),
        )
    else:
        lines = ["👥 <b>Администраторы:</b>", ""]
        for a in admins:
            name = a["name"] or a["username"] or str(a["user_id"])
            lines.append(f"• {name} (ID: {a['user_id']})")
        await callback.message.edit_text("\n".join(lines), reply_markup=admin_menu_kb())
    await callback.answer()


async def cb_admin_add(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AdminFlow.waiting_add_id)
    await callback.message.edit_text(
        "➕ Отправь мне Telegram ID пользователя, которого нужно сделать админом.\n\n"
        "<i>Это число. Его можно узнать у @userinfobot.</i>",
        reply_markup=back_kb("back:admin"),
    )
    await callback.answer()


async def cb_admin_remove(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AdminFlow.waiting_remove_id)
    await callback.message.edit_text(
        "➖ Отправь мне Telegram ID пользователя, которого нужно убрать из админов.",
        reply_markup=back_kb("back:admin"),
    )
    await callback.answer()


async def cb_back_admin(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text(
        "⚙️ <b>Админ-настройки</b>",
        reply_markup=admin_menu_kb(),
    )
    await callback.answer()


@router.message(AdminFlow.waiting_add_id)
async def msg_admin_add(message: Message, state: FSMContext) -> None:
    try:
        user_id = int(message.text.strip())
    except ValueError:
        await message.answer("Это не похоже на число. Отправь Telegram ID (число).")
        return

    db.add_admin(user_id, None, None)
    await state.clear()
    await message.answer(
        f"✅ Пользователь {user_id} добавлен в админы.",
        reply_markup=admin_menu_kb(),
    )


@router.message(AdminFlow.waiting_remove_id)
async def msg_admin_remove(message: Message, state: FSMContext) -> None:
    try:
        user_id = int(message.text.strip())
    except ValueError:
        await message.answer("Это не похоже на число. Отправь Telegram ID (число).")
        return

    db.remove_admin(user_id)
    await state.clear()
    await message.answer(
        f"✅ Пользователь {user_id} убран из админов.",
        reply_markup=admin_menu_kb(),
    )


# --------------------------------------------------------------------------- #
# Единый диспетчер callback-запросов
# --------------------------------------------------------------------------- #

@router.callback_query()
async def callback_dispatch(callback: CallbackQuery, state: FSMContext) -> None:
    """Обрабатывает все inline-кнопки по значению callback.data.

    Используем один обработчик с if/elif вместо отдельных F.callback_data,
    чтобы гарантированно ловить кнопки в любой версии aiogram.
    """
    data = callback.data or ""
    cur_state = await state.get_state()

    # Строковые имена состояний для корректного сравнения.
    ST_LOC = RequestFlow.choosing_location.state
    ST_EVENT = RequestFlow.asking_event.state
    ST_THR = RequestFlow.asking_threshold.state

    # Главное меню и навигация (доступны всегда).
    if data == "back:main":
        await cb_back_main(callback, state)
        return

    if data == "new_request":
        await cb_new_request(callback, state)
        return

    if data == "past_requests":
        await cb_past_requests(callback, state)
        return

    if data == "admin_settings":
        await cb_admin_settings(callback, state)
        return

    # Админ-настройки (внутри админ-меню).
    if data == "admin:list":
        await cb_admin_list(callback)
        return
    if data == "admin:add":
        await cb_admin_add(callback, state)
        return
    if data == "admin:remove":
        await cb_admin_remove(callback, state)
        return
    if data == "back:admin":
        await cb_back_admin(callback, state)
        return

    # Выбор точки (только в состоянии choosing_location).
    if data.startswith("location:"):
        if cur_state == ST_LOC:
            await cb_location(callback, state)
        else:
            await callback.answer("Сначала нажми «Новая заявка»", show_alert=True)
        return

    # Вопрос про мероприятие (только в состоянии asking_event).
    if data.startswith("event:"):
        if cur_state == ST_EVENT:
            await cb_event(callback, state)
        else:
            await callback.answer()
        return

    # Пороговые вопросы Да/Нет (только в состоянии asking_threshold).
    if data.startswith("thr:"):
        if data == "thr:back_amount":
            # «Назад» с экрана ввода остатка.
            await cb_threshold_back_amount(callback, state)
        elif cur_state == ST_THR:
            if data == "thr:back":
                await cb_threshold_back(callback, state)
            else:
                await cb_threshold(callback, state)
        else:
            await callback.answer()
        return

    # Пропуск свободного вопроса.
    if data == "back:free_skip":
        await cb_free_skip(callback, state)
        return

    # Кнопка «Назад» на свободном вопросе.
    if data == "free:back":
        await cb_free_back(callback, state)
        return

    # Неизвестная кнопка.
    logger.info("Неизвестный callback data=%r state=%r", data, cur_state)
    await callback.answer()


async def main() -> None:
    if not config.BOT_TOKEN:
        raise RuntimeError(
            "BOT_TOKEN не задан. Впиши токен в config.py или задай "
            "переменную окружения BOT_TOKEN."
        )

    db.init_db()

    bot = Bot(
        token=config.BOT_TOKEN,
        default=DefaultBotProperties(parse_mode="HTML"),
    )
    dp = Dispatcher()
    dp.include_router(router)

    logger.info("Бот запускается... КОД_ВЕРСИЯ=stable-v5")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
