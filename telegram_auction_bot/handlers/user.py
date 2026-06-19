"""Пользователь: /start (в т.ч. по ссылке «Войти» из канала), /status."""
import time

from aiogram import Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import Message

import texts.ru as t
from database.db import Database
from services.payment_service import PaymentService

router = Router(name="user")


@router.message(CommandStart())
async def cmd_start(
    message: Message,
    command: CommandObject,
    db: Database,
    payment_service: PaymentService,
) -> None:
    await db.upsert_user(message.from_user.id, message.from_user.username, message.from_user.first_name)

    if (command.args or "") == "join":
        await _try_join(message, db, payment_service)
        return

    await message.answer(t.START_TEXT)


async def _try_join(message: Message, db: Database, payment_service: PaymentService) -> None:
    auction = await db.get_current_auction()
    if not auction or auction["status"] != "join_phase":
        await message.answer(t.JOIN_CLOSED)
        return

    if await db.is_participant(auction["auction_id"], message.from_user.id):
        await message.answer(t.JOIN_ALREADY)
        return

    players = await db.get_participants(auction["auction_id"])
    if len(players) >= auction["max_players"]:
        await message.answer(t.JOIN_FULL)
        return

    await payment_service.send_entry_invoice(
        message.from_user.id, auction["entry_fee"], auction["item_name"]
    )


@router.message(Command("status"))
async def cmd_status(message: Message, db: Database) -> None:
    auction = await db.get_current_auction()
    if not auction:
        await message.answer(t.STATUS_NONE)
        return

    if auction["status"] == "created":
        await message.answer(t.STATUS_CREATED)
        return

    if auction["status"] == "join_phase":
        players = await db.get_participants(auction["auction_id"])
        remaining = max(0, int(auction["join_ends_at"] - time.time()))
        await message.answer(
            t.STATUS_JOIN.format(current=len(players), max=auction["max_players"], time_left=remaining)
        )
        return

    if auction["status"] == "active":
        remaining = max(0, int(auction["ends_at"] - time.time()))
        leader = auction["highest_bidder_username"] or "—"
        await message.answer(
            t.STATUS_ACTIVE.format(price=auction["current_price"], leader=leader, time_left=remaining)
        )
