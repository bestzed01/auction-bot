"""Telegram Stars: предпроверка и подтверждение оплаты входа."""
from aiogram import F, Router
from aiogram.types import Message, PreCheckoutQuery

import texts.ru as t
from database.db import Database
from services.auction_service import AuctionService
from utils.helpers import display_name

router = Router(name="payments")


@router.pre_checkout_query()
async def process_pre_checkout(pre_checkout_query: PreCheckoutQuery, db: Database) -> None:
    auction = await db.get_current_auction()

    if not auction or auction["status"] != "join_phase":
        await pre_checkout_query.answer(ok=False, error_message=t.JOIN_CLOSED)
        return

    if await db.is_participant(auction["auction_id"], pre_checkout_query.from_user.id):
        await pre_checkout_query.answer(ok=False, error_message=t.JOIN_ALREADY)
        return

    players = await db.get_participants(auction["auction_id"])
    if len(players) >= auction["max_players"]:
        await pre_checkout_query.answer(ok=False, error_message=t.JOIN_FULL)
        return

    await pre_checkout_query.answer(ok=True)


@router.message(F.successful_payment)
async def process_successful_payment(message: Message, db: Database, auction_service: AuctionService) -> None:
    auction = await db.get_current_auction()
    if not auction or auction["status"] != "join_phase":
        await message.answer(t.PAYMENT_BUT_CLOSED)
        return

    username = display_name(message.from_user)
    charge_id = message.successful_payment.telegram_payment_charge_id
    await db.add_participant(auction["auction_id"], message.from_user.id, username, charge_id)

    await message.answer(t.JOIN_CONFIRMED)
    await auction_service.notify_participant_joined(auction["auction_id"])
