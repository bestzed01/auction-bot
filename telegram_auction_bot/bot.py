"""
Точка входа.

Запуск:
    python bot.py

Перед запуском: .env (см. .env.example) — BOT_TOKEN, CHANNEL_ID, ADMIN_ID.
"""
import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.types import BotCommand, BotCommandScopeChat

import config
from database.db import Database
from handlers.admin import router as admin_router
from handlers.bidding import router as bidding_router
from handlers.payments import router as payments_router
from handlers.user import router as user_router
from services.auction_service import AuctionService
from services.payment_service import PaymentService

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("auction_bot")


async def set_bot_commands(bot: Bot) -> None:
    await bot.set_my_commands([
        BotCommand(command="start", description="Начать"),
        BotCommand(command="status", description="Статус аукциона"),
    ])

    admin_commands = [
        BotCommand(command="create_auction", description="Создать аукцион"),
        BotCommand(command="start_join_phase", description="Открыть набор"),
        BotCommand(command="start_auction", description="Запустить принудительно"),
        BotCommand(command="end_auction", description="Завершить"),
        BotCommand(command="cancel_auction", description="Отменить"),
        BotCommand(command="list_players", description="Список игроков"),
    ]
    for admin_id in config.ADMIN_IDS:
        try:
            await bot.set_my_commands(admin_commands, scope=BotCommandScopeChat(chat_id=admin_id))
        except Exception:
            # обычно — администратор ещё не писал боту, это не критично
            pass


async def main() -> None:
    if not config.BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN не задан. Заполните .env (см. .env.example).")
    if not config.CHANNEL_ID:
        raise RuntimeError("CHANNEL_ID не задан. Заполните .env (см. .env.example).")
    if not config.ADMIN_IDS:
        raise RuntimeError("ADMIN_ID не задан. Без него админ-команды недоступны никому.")

    bot = Bot(token=config.BOT_TOKEN, default=DefaultBotProperties(parse_mode=None))
    dp = Dispatcher()

    db = Database(config.DB_PATH)
    await db.connect()

    payment_service = PaymentService(bot)
    auction_service = AuctionService(bot, db, payment_service, config.CHANNEL_ID)

    dp["db"] = db
    dp["payment_service"] = payment_service
    dp["auction_service"] = auction_service

    dp.include_router(admin_router)
    dp.include_router(payments_router)
    dp.include_router(bidding_router)
    dp.include_router(user_router)

    await set_bot_commands(bot)

    try:
        await bot.delete_webhook(drop_pending_updates=True)
        logger.info("Бот запущен. Admin ID: %s", config.ADMIN_IDS)
        await dp.start_polling(bot)
    finally:
        await db.close()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
