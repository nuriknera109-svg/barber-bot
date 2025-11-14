import asyncio
import json
from pathlib import Path
import logging

from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton
from aiogram.enums import ChatType
from apscheduler.schedulers.asyncio import AsyncIOScheduler

# -------------------------------------------------
# НАСТРОЙКИ
# -------------------------------------------------
# Твой токен бота (из BotFather)
BOT_TOKEN = "8297653284:AAFhobDqnxKmrL70MShvobkW1REp5Wp5txk"

# Сколько отработок нужно ученику
TOTAL_PRACTICES = 10

# Файлы для хранения данных
PROGRESS_FILE = Path("progress.json")      # прогресс учеников
GROUP_CHAT_ID_FILE = Path("group_chat_id.txt")  # id общего чата

# Часовой пояс и время напоминаний
TIMEZONE = "Europe/Amsterdam"
REMINDER_HOUR = 20   # 20:00
REMINDER_MINUTE = 0  # 20:00

# Логирование (чтобы видеть, что делает бот)
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Инициализация бота и диспетчера
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# Клавиатура с кнопкой "Сдать отработку"
submit_keyboard = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text="💈 Сдать отработку")]],
    resize_keyboard=True
)

# -------------------------------------------------
# ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# -------------------------------------------------
def load_progress() -> dict:
    """Загрузка прогресса из файла progress.json"""
    if not PROGRESS_FILE.exists():
        return {}
    with PROGRESS_FILE.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_progress(data: dict):
    """Сохранение прогресса"""
    with PROGRESS_FILE.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def get_group_chat_id():
    """Загрузка id группового чата"""
    if not GROUP_CHAT_ID_FILE.exists():
        return None
    try:
        return int(GROUP_CHAT_ID_FILE.read_text().strip())
    except ValueError:
        return None


def set_group_chat_id(chat_id: int):
    """Сохранение id группового чата"""
    GROUP_CHAT_ID_FILE.write_text(str(chat_id))


# -------------------------------------------------
# ХЕНДЛЕРЫ КОМАНД
# -------------------------------------------------
@dp.message(F.text == "/start")
async def cmd_start(message: Message):
    await message.answer(
        "Привет! Я бот твоей барбер-школы 💈\n\n"
        "Я помогаю:\n"
        "• напоминать об отработках\n"
        "• считать, сколько отработок ты уже сделал\n"
        f"• довести тебя до цели: {TOTAL_PRACTICES} из {TOTAL_PRACTICES} моделей 💪\n\n"
        "Добавь меня в общий чат с учениками и там введи команду /setgroup.",
        reply_markup=submit_keyboard
    )


@dp.message(F.text == "/setgroup")
async def cmd_setgroup(message: Message):
    # Команда должна вызываться в группе
    if message.chat.type in (ChatType.GROUP, ChatType.SUPERGROUP):
        set_group_chat_id(message.chat.id)
        await message.answer("✅ Этот чат установлен как ГРУППА для ежедневных напоминаний.")
        logger.info(f"Установлен групповой чат: {message.chat.id}")
    else:
        await message.answer("Эту команду нужно запустить в общем групповом чате с учениками.")


# -------------------------------------------------
# НАПОМИНАНИЕ В ГРУППЕ
# -------------------------------------------------
async def send_daily_reminder():
    """Функция, которая раз в день шлёт напоминание в общий чат."""
    group_chat_id = get_group_chat_id()
    if group_chat_id is None:
        logger.info("Групповой чат не настроен, напоминание не отправлено.")
        return

    text = (
        "🕒 Ребята, время отработки!\n\n"
        "Скиньте фото/видео сегодняшней модели.\n"
        "Нажмите «💈 Сдать отработку», чтобы отправить работу."
    )
    await bot.send_message(chat_id=group_chat_id, text=text, reply_markup=submit_keyboard)
    logger.info(f"Отправлено напоминание в чат {group_chat_id}")


# -------------------------------------------------
# ЛОГИКА С ОТРАБОТКАМИ
# -------------------------------------------------
@dp.message(F.text == "💈 Сдать отработку")
async def handle_submit(message: Message):
    await message.answer(
        "Отлично! 🙌\n"
        "Пришли, пожалуйста:\n"
        "• Фото спереди\n"
        "• Сбоку\n"
        "• Сзади\n"
        "И коротко напиши:\n"
        "• На каких насадках работал\n"
        "• Что было сложнее всего.",
    )


@dp.message(F.photo)
async def handle_photo(message: Message):
    """Каждое фото засчитываем как +1 отработка (можно усложнить позже)."""
    user_id = str(message.from_user.id)
    username = message.from_user.username or message.from_user.full_name

    progress = load_progress()
    user_count = progress.get(user_id, 0)

    # Если ученик уже выполнил план
    if user_count >= TOTAL_PRACTICES:
        await message.answer(
            f"Ты уже выполнил план: {TOTAL_PRACTICES} из {TOTAL_PRACTICES} ✅\n"
            "Можешь продолжать отрабатывать для прокачки, но по плану ты уже красавчик 💪\n\n"
            "Если хочешь — напиши: «Хочу пройти тест», и тренер даст тебе доступ."
        )
        return

    # Увеличиваем счётчик
    user_count += 1
    progress[user_id] = user_count
    save_progress(progress)

    remaining = TOTAL_PRACTICES - user_count

    if user_count < TOTAL_PRACTICES:
        await message.answer(
            f"Работа принята, {username}! 🔥\n"
            f"Твой прогресс: {user_count} из {TOTAL_PRACTICES} отработок.\n"
            f"Осталось: {remaining}.\n\n"
            "Продолжай в том же духе! 💈"
        )
    else:
        # Последняя отработка
        await message.answer(
            f"ПОЗДРАВЛЯЮ, {username}! 🎉\n\n"
            f"Ты выполнил весь план: {TOTAL_PРАCTICES} из {TOTAL_PRACTICES} отработок.\n"
            "Это сильный шаг вперёд как барбер 💪\n\n"
            "Готов закрепить знания?\n"
            "Напиши: «Хочу пройти тест», и я предложу тебе тест по материалу (тест добавим позже)."
        )


@dp.message(F.text)
async def text_handler(message: Message):
    """Обрабатываем текст 'Хочу пройти тест' (пока заглушка)."""
    if message.text.strip().lower() == "хочу пройти тест":
        await message.answer(
            "Отлично, что ты хочешь пройти тест! 🔥\n\n"
            "Скоро здесь появится тест по материалу.\n"
            "Пока что тренер увидит, что ты готов к проверке знаний."
        )


# -------------------------------------------------
# ЗАПУСК БОТА
# -------------------------------------------------
async def main():
    # Планировщик напоминаний
    scheduler = AsyncIOScheduler(timezone=TIMEZONE)
    scheduler.add_job(send_daily_reminder, "cron", hour=REMINDER_HOUR, minute=REMINDER_MINUTE)
    scheduler.start()

    logger.info("Бот запущен.")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
