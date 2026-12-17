"""Состояния конечного автомата (FSM) для процесса заполнения заявки."""

from aiogram.fsm.state import State, StatesGroup


class RequestFlow(StatesGroup):
    choosing_location = State()
    asking_event = State()

    # Пороговые вопросы. waiting_threshold используется для всех 8 вопросов;
    # конкретный пункт храним в FSMContext data под ключом 'current_threshold'.
    asking_threshold = State()
    waiting_threshold_amount = State()

    # Свободные (текстовые) вопросы — один общий стейт, индекс в data.
    asking_free = State()


class AdminFlow(StatesGroup):
    waiting_add_id = State()
    waiting_remove_id = State()
