"""
Админ-панель. Весь роутер закрыт фильтром IsAdmin — недопустимый
пользователь не доходит ни до одного хендлера в этом файле.
"""
from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from database.db import Database
from filters.is_admin import IsAdmin
import texts.ru as t
from services.auction_service import AuctionError, AuctionService

router = Router(name="admin")
router.message.filter(IsAdmin())


@router.message(Command("create_auction"))
async def cmd_create_auction(message: Message, command: CommandObject, auction_service: AuctionService) -> None:
    args = (command.args or "").split()
    if len(args) != 8:
        await message.answer(t.ADMIN_USAGE_CREATE)
        return

    item_name = args[0].replace("_", " ")
    try:
        nums = [int(x) for x in args[1:]]
        if any(n <= 0 for n in nums):
            raise ValueError
    except ValueError:
        await message.answer(t.ADMIN_INVALID_NUMBERS)
        return

    entry_fee, max_players, min_players, starting_price, bid_step, auction_timer, join_duration = nums

    if min_players > max_players:
        await message.answer(t.ADMIN_MIN_GT_MAX)
        return

    try:
        auction_id = await auction_service.create_auction(
            item_name, entry_fee, max_players, min_players,
            starting_price, bid_step, auction_timer, join_duration,
        )
    except AuctionError as e:
        await message.answer(str(e))
        return

    await message.answer(t.ADMIN_CREATED.format(id=auction_id, item=item_name))


@router.message(Command("start_join_phase"))
async def cmd_start_join_phase(message: Message, auction_service: AuctionService) -> None:
    try:
        await auction_service.start_join_phase()
    except AuctionError as e:
        await message.answer(str(e))
        return
    await message.answer(t.ADMIN_JOIN_PHASE_STARTED)


@router.message(Command("start_auction"))
async def cmd_start_auction(message: Message, auction_service: AuctionService) -> None:
    try:
        await auction_service.force_start_auction()
    except AuctionError as e:
        await message.answer(str(e))
        return
    await message.answer(t.ADMIN_AUCTION_FORCE_STARTED)


@router.message(Command("end_auction"))
async def cmd_end_auction(message: Message, db: Database, auction_service: AuctionService) -> None:
    auction = await db.get_current_auction()
    if not auction or auction["status"] != "active":
        await message.answer(t.ADMIN_NO_ACTIVE_AUCTION)
        return
    await auction_service.end_auction(auction["auction_id"])
    await message.answer(t.ADMIN_AUCTION_ENDED)


@router.message(Command("cancel_auction"))
async def cmd_cancel_auction(message: Message, db: Database, auction_service: AuctionService) -> None:
    auction = await db.get_current_auction()
    if not auction:
        await message.answer(t.ADMIN_NOTHING_TO_CANCEL)
        return
    try:
        refunded = await auction_service.cancel_auction(auction["auction_id"])
    except AuctionError as e:
        await message.answer(str(e))
        return
    await message.answer(t.ADMIN_CANCELLED.format(refunded=refunded))


@router.message(Command("list_players"))
async def cmd_list_players(message: Message, db: Database) -> None:
    auction = await db.get_current_auction()
    if not auction:
        await message.answer(t.ADMIN_NOTHING_TO_CANCEL)
        return

    players = await db.get_participants(auction["auction_id"])
    if not players:
        await message.answer(t.ADMIN_NO_PLAYERS)
        return

    lines = [t.ADMIN_PLAYERS_TITLE.format(count=len(players), max=auction["max_players"])]
    for i, p in enumerate(players, start=1):
        lines.append(f"{i}. {p['username']} (id {p['user_id']})")
    await message.answer("\n".join(lines))
