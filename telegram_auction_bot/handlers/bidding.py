"""Кнопка «Ставка» под живым сообщением аукциона."""
from aiogram import F, Router
from aiogram.types import CallbackQuery

from services.auction_service import AuctionService
from utils.helpers import display_name

router = Router(name="bidding")


@router.callback_query(F.data.startswith("bid:"))
async def cb_bid(callback: CallbackQuery, auction_service: AuctionService) -> None:
    auction_id = int(callback.data.split(":", 1)[1])
    username = display_name(callback.from_user)

    result = await auction_service.process_bid(auction_id, callback.from_user.id, username)

    if result.success:
        await callback.answer()
    else:
        await callback.answer(result.message, show_alert=True)
