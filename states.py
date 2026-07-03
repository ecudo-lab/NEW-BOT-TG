from aiogram.fsm.state import State, StatesGroup


class WelcomeStates(StatesGroup):
    waiting_for_text = State()
