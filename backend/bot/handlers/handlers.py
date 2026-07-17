import logging
import asyncio
import aiohttp
from aiogram import Bot, Dispatcher, types, F
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.exceptions import TelegramRetryAfter, TelegramNetworkError
from bot.services.rag import get_answer, get_answer_stream
from bot.services.stt import transcribe_audio
import os
from datetime import datetime
from aiohttp import web

from dotenv import load_dotenv
from bot.config import (
    TG_BOT_TOKEN,
    TELEGRAM_PROXY,
    API_BASE_URL,
    WEB_SERVER_PORT,
    STREAM_UPDATE_INTERVAL,
    MAX_HISTORY_LENGTH,
    MAX_PROXY_RETRIES,
)

load_dotenv()

proxy = os.getenv("HTTPS_PROXY") or os.getenv("HTTP_PROXY")
if proxy:
    os.environ["HTTP_PROXY"] = proxy
    os.environ["HTTPS_PROXY"] = proxy

TOKEN = TG_BOT_TOKEN
TELEGRAM_PROXY = (
    os.getenv("TELEGRAM_PROXY") or os.getenv("HTTPS_PROXY") or os.getenv("HTTP_PROXY")
)
API_BASE_URL = os.getenv("API_BASE_URL", API_BASE_URL)

bot_kwargs = {"default": DefaultBotProperties(parse_mode="HTML")}
if TELEGRAM_PROXY:
    bot_kwargs["session"] = AiohttpSession(proxy=TELEGRAM_PROXY)

bot = Bot(token=TOKEN, **bot_kwargs)
dp = Dispatcher()

# Хранилище истории диалогов (в продакшене заменить на БД)
dialogues = {}


def get_history(user_id: int):
    """Получить историю диалога пользователя"""
    return dialogues.get(user_id, [])


def add_to_history(user_id: int, role: str, text: str):
    """Добавить сообщение в историю"""
    if user_id not in dialogues:
        dialogues[user_id] = []
    dialogues[user_id].append((role, text))
    if len(dialogues[user_id]) > MAX_HISTORY_LENGTH:
        dialogues[user_id] = dialogues[user_id][-MAX_HISTORY_LENGTH:]


async def save_dialogue_to_api(
    user_id: int, user_name: str, question: str, answer: str
):
    """Сохранить диалог в API"""
    try:
        logging.info(f"Saving dialogue to API: {user_name} - {question[:50]}...")

        dummy_id = int(datetime.now().timestamp())

        payload = {
            "id": dummy_id,
            "userId": user_id,
            "userName": user_name,
            "question": question,
            "answer": answer,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M"),
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{API_BASE_URL}/api/dialogues",
                json=payload,
                timeout=aiohttp.ClientTimeout(total=5),
            ) as response:

                if response.status == 200:
                    logging.info("Dialogue saved successfully")
                else:
                    error_text = await response.text()
                    logging.error(
                        f"API rejected request with status {response.status}: {error_text}"
                    )

    except Exception as e:
        logging.error(f"Failed to save dialogue to API due to network/code error: {e}")


async def stream_answer(message: types.Message, query: str, history: list):
    """Стриминг ответа от LLM с настоящим streaming"""
    logging.info("DEBUG: stream_answer - Начало")

    msg = await message.answer("⏳ Думаю...")
    logging.info("DEBUG: stream_answer - Сообщение 'Думаю' отправлено")

    full_text = ""
    last_update_len = 0
    update_interval = STREAM_UPDATE_INTERVAL

    try:
        async for chunk in get_answer_stream(query, history):
            full_text += chunk

            if len(full_text) - last_update_len >= update_interval:
                try:
                    await bot.edit_message_text(
                        full_text + "▌",
                        chat_id=msg.chat.id,
                        message_id=msg.message_id,
                    )
                    last_update_len = len(full_text)
                except Exception as e:
                    logging.warning(f"DEBUG: Ошибка обновления стриминга: {e}")
                    pass

        logging.info(
            f"DEBUG: stream_answer - Цикл завершен. Длина ответа: {len(full_text)}"
        )

    except Exception as e:
        logging.error(
            f"DEBUG: !!! КРИТИЧЕСКАЯ ОШИБКА ВНУТРИ ЦИКЛА STREAM_ANSWER: {e}",
            exc_info=True,
        )
        raise
    try:
        logging.info("DEBUG: stream_answer - Финальное обновление")
        await bot.edit_message_text(
            full_text,
            chat_id=msg.chat.id,
            message_id=msg.message_id,
        )
    except Exception as e:
        logging.error(f"DEBUG: Ошибка финального обновления: {e}")
        pass

    logging.info("DEBUG: stream_answer - Успешное завершение")
    return full_text


@dp.message(F.voice)
async def handle_voice(message: types.Voice):
    user_id = message.from_user.id
    user_name = message.from_user.username or message.from_user.first_name or "unknown"
    try:
        file = await bot.get_file(message.voice.file_id)
        telegram_file_url = f"https://api.telegram.org/file/bot{TOKEN}/{file.file_path}"

        text = await transcribe_audio(telegram_file_url)
        if not text:
            await message.answer(
                "Не удалось распознать голосовое сообщение. Попробуйте ещё раз или напишите текст."
            )
            return

        add_to_history(user_id, "user", text)
        history = get_history(user_id)
        answer = await stream_answer(message, text, history)
        add_to_history(user_id, "assistant", answer)

        await save_dialogue_to_api(user_id, f"@{user_name}", text, answer)

    except Exception as e:
        logging.error(f"Error processing voice: {e}")
        await message.answer(
            "Произошла ошибка при обработке голосового сообщения. Пожалуйста, свяжитесь с менеджером."
        )


@dp.message(F.text, F.text.startswith("/start"))
async def handle_start(message: types.Message):
    user_id = message.from_user.id
    dialogues[user_id] = []
    await message.answer(
        "👋 Здравствуйте! Я — ассистент агента по недвижимости.\n\n"
        "Я могу помочь с вопросами по:\n"
        "• ЖК Бестселлер (Москва)\n"
        "• ЖК Алиса (Екатеринбург)\n"
        "• Вознаграждениям агентов\n"
        "• Финансовым инструментам (ипотека, рассрочка)\n"
        "• Контактам с менеджером\n\n"
        "Просто напишите свой вопрос или отправьте голосовое сообщение."
    )


@dp.message(F.text)
async def handle_text(message: types.Message):
    user_id = message.from_user.id
    user_name = message.from_user.username or message.from_user.first_name or "unknown"
    text = message.text

    logging.info(f"DEBUG: Начало обработки сообщения от {user_id}")

    add_to_history(user_id, "user", text)
    history = get_history(user_id)

    answer = None
    try:
        logging.info("DEBUG: Вызов stream_answer")
        answer = await stream_answer(message, text, history)
        add_to_history(user_id, "assistant", answer)
        logging.info("DEBUG: stream_answer завершен успешно")
    except Exception as e:
        logging.error(
            f"DEBUG: !!! КРИТИЧЕСКАЯ ОШИБКА В STREAM_ANSWER: {e}", exc_info=True
        )
        await message.answer("Ошибка при генерации ответа.")
        return

    try:
        logging.info(f"DEBUG: Вызов save_dialogue_to_api для {user_id}")
        await save_dialogue_to_api(user_id, f"@{user_name}", text, answer)
        logging.info("DEBUG: Сохранение успешно")
    except Exception as e:
        logging.error(f"DEBUG: !!! ОШИБКА ПРИ ВЫЗОВЕ API: {e}", exc_info=True)