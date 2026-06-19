"""
Сервис рассылки сообщений в канал.

Зачем нужен отдельный сервис: при частых ставках бот может слать
сообщения в канал очень часто. Telegram ограничивает частоту сообщений
от ботов в один чат, поэтому здесь добавлен простой троттлинг —
гарантированная минимальная пауза между сообщениями.
"""
import asyncio
import time
from typing import Optional

from aiogram import Bot
from aiogram.types import InlineKeyboardMarkup, Message

import config


class Broadcaster:
    def __init__(self, bot: Bot, chat_id: int, min_interval: float = config.CHANNEL_SEND_INTERVAL):
        self.bot = bot
        self.chat_id = chat_id
        self.min_interval = min_interval
        self._lock = asyncio.Lock()
        self._last_sent = 0.0

    async def send(self, text: str, reply_markup: Optional[InlineKeyboardMarkup] = None) -> Message:
        async with self._lock:
            now = time.monotonic()
            delay = self.min_interval - (now - self._last_sent)
            if delay > 0:
                await asyncio.sleep(delay)
            message = await self.bot.send_message(self.chat_id, text, reply_markup=reply_markup)
            self._last_sent = time.monotonic()
            return message
