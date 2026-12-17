import asyncio
import logging
import re
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage

from agent_core import run_agent_sync
from config import TELEGRAM_BOT_TOKEN
from database import db

logging.basicConfig(level=logging.INFO)
bot = Bot(token=TELEGRAM_BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)


# --- FSM СОСТОЯНИЯ ДЛЯ АНКЕТЫ ---
class Onboarding(StatesGroup):
    name = State()
    gender = State()
    age = State()
    height = State()
    weight = State()
    waist = State()
    hips = State()
    chest = State()


# --- ХЭНДЛЕРЫ АНКЕТЫ ---
@dp.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    user = db.get_user(message.from_user.id)
    if user:
        await message.answer(
            f"С возвращением, {user['name']}! 💪\n\n"
            f"Твои параметры: {user['age']} лет, {user['weight_kg']} кг, "
            f"{user['height_cm']} см.\n\n"
            f"Чем займемся сегодня? Спроси 'Рассчитай ИМТ' или 'Подбери тренировку'."
        )
        return

    await message.answer(
        "Привет! 👋 Я твой персональный фитнес-ассистент.\n\n"
        "Давай познакомимся — это займет 1 минуту.\n"
        "Я рассчитаю твой *ИМТ*, *индекс талия/бедра* и составлю персональный план.\n\n"
        "📏 *Совет:* Для точных замеров используй сантиметровую ленту утром натощак.\n\n"
        "Как тебя зовут?",
        parse_mode="Markdown"
    )
    await state.set_state(Onboarding.name)


@dp.message(Onboarding.name)
async def process_name(message: types.Message, state: FSMContext):
    await state.update_data(name=message.text.strip().capitalize())
    await message.answer("Приятно познакомиться! Укажи свой пол (мужской / женский):")
    await state.set_state(Onboarding.gender)


@dp.message(Onboarding.gender)
async def process_gender(message: types.Message, state: FSMContext):
    gender = message.text.strip().lower()
    if gender not in ['мужской', 'женский', 'мужчина', 'женщина', 'male', 'female']:
        await message.answer("Пожалуйста, напиши 'мужской' или 'женский'.")
        return
    await state.update_data(gender=gender)
    await message.answer("Отлично. Сколько тебе полных лет?")
    await state.set_state(Onboarding.age)


@dp.message(Onboarding.age)
async def process_age(message: types.Message, state: FSMContext):
    try:
        age = int(message.text)
        if age < 14 or age > 100:
            raise ValueError
    except ValueError:
        await message.answer("Пожалуйста, введи возраст числом (от 14 до 100).")
        return
    await state.update_data(age=age)
    await message.answer("Какой у тебя рост в см?")
    await state.set_state(Onboarding.height)


@dp.message(Onboarding.height)
async def process_height(message: types.Message, state: FSMContext):
    try:
        height = float(message.text.replace(',', '.'))
        if height < 100 or height > 250:
            raise ValueError
    except ValueError:
        await message.answer("Пожалуйста, введи рост числом в см (например, 182).")
        return
    await state.update_data(height_cm=height)
    await message.answer("Какой у тебя текущий вес в кг?")
    await state.set_state(Onboarding.weight)


@dp.message(Onboarding.weight)
async def process_weight(message: types.Message, state: FSMContext):
    try:
        weight = float(message.text.replace(',', '.'))
        if weight < 30 or weight > 300:
            raise ValueError
    except ValueError:
        await message.answer("Пожалуйста, введи вес числом в кг (например, 85.5).")
        return
    await state.update_data(weight_kg=weight)
    await message.answer(
        "📏 Теперь замеры тела (сантиметровой лентой):\n\n"
        "*Талия* — на уровне пупка, на выдохе, не натягивая ленту.\n\n"
        "Введи объем талии в см:",
        parse_mode="Markdown"
    )
    await state.set_state(Onboarding.waist)


@dp.message(Onboarding.waist)
async def process_waist(message: types.Message, state: FSMContext):
    try:
        waist = float(message.text.replace(',', '.'))
        if waist < 40 or waist > 200:
            raise ValueError
    except ValueError:
        await message.answer("Введи объем талии числом в см (например, 85).")
        return
    await state.update_data(waist_cm=waist)
    await message.answer(
        "*Бедра* — в самой широкой части ягодиц.\n\n"
        "Введи объем бедер в см:",
        parse_mode="Markdown"
    )
    await state.set_state(Onboarding.hips)


@dp.message(Onboarding.hips)
async def process_hips(message: types.Message, state: FSMContext):
    try:
        hips = float(message.text.replace(',', '.'))
        if hips < 50 or hips > 200:
            raise ValueError
    except ValueError:
        await message.answer("Введи объем бедер числом в см.")
        return
    await state.update_data(hips_cm=hips)
    await message.answer(
        "*Грудь* — по самым выступающим точкам.\n\n"
        "Введи объем груди в см:",
        parse_mode="Markdown"
    )
    await state.set_state(Onboarding.chest)


@dp.message(Onboarding.chest)
async def process_chest(message: types.Message, state: FSMContext):
    try:
        chest = float(message.text.replace(',', '.'))
        if chest < 50 or chest > 200:
            raise ValueError
    except ValueError:
        await message.answer("Введи объем груди числом в см.")
        return

    data = await state.get_data()
    user_id = message.from_user.id

    # Сохраняем ВСЕ данные в БД
    db.add_user(
        user_id, data['name'], data['gender'], data['age'],
        data['height_cm'], data['weight_kg'],
        data['waist_cm'], data['hips_cm'], chest
    )
    await state.clear()

    await message.answer(
        f"✅ Отлично, {data['name']}! Все данные сохранены.\n\n"
        f"⏳ Сейчас рассчитаю твой ИМТ и составлю персональные рекомендации..."
    )

    # 🔥 АВТОГЕНЕРАЦИЯ СТАРТОВЫХ РЕКОМЕНДАЦИЙ через LLM
    initial_prompt = (
        f"Я только что зарегистрировался. Мои полные параметры: "
        f"{data['age']} лет, пол {data['gender']}, "
        f"{data['weight_kg']} кг, {data['height_cm']} см, "
        f"талия {data['waist_cm']} см, бедра {data['hips_cm']} см, грудь {chest} см. "
        f"Рассчитай мой ИМТ и все показатели тела. "
        f"Дай подробные предварительные рекомендации по питанию и тренировкам."
    )

    user_data = db.get_user(user_id)
    loop = asyncio.get_running_loop()
    response = await loop.run_in_executor(None, run_agent_sync, initial_prompt, user_id, user_data)

    if not isinstance(response, str):
        response = str(response)

    # Обработка графиков, если LLM их сгенерирует
    if "chart_url" in response:
        url_match = re.search(r'https://quickchart\.io/chart\?[^\s\)]+', response)
        if url_match:
            chart_url = url_match.group(0)
            clean_response = response.replace(chart_url, "").strip()
            await message.answer_photo(
                photo=chart_url,
                caption=clean_response if clean_response else "📊 Вот твой график!"
            )
            return

    for i in range(0, len(response), 4000):
        await message.answer(response[i:i + 4000])


# --- ГЛАВНЫЙ РОУТЕР СООБЩЕНИЙ ---
@dp.message(F.text)
async def handle_message(message: types.Message, state: FSMContext):
    # Если пользователь в процессе анкеты, FSM сам перехватит
    current_state = await state.get_state()
    if current_state is not None:
        return

    user_id = message.from_user.id
    user_data = db.get_user(user_id)

    if not user_data:
        await cmd_start(message, state)
        return

    await bot.send_chat_action(chat_id=message.chat.id, action="typing")
    loop = asyncio.get_running_loop()
    response = await loop.run_in_executor(None, run_agent_sync, message.text, user_id, user_data)

    if not isinstance(response, str):
        response = str(response)

    if "chart_url" in response:
        url_match = re.search(r'https://quickchart\.io/chart\?[^\s\)]+', response)
        if url_match:
            chart_url = url_match.group(0)
            clean_response = response.replace(chart_url, "").strip()
            await message.answer_photo(
                photo=chart_url,
                caption=clean_response if clean_response else "📊 Вот твой график!"
            )
            return

    for i in range(0, len(response), 4000):
        await message.answer(response[i:i + 4000])


async def main():
    print("🚀 Запуск универсального Telegram-бота...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
    