"""
Ядро системы аукциона.

Главный принцип: ОДНО сообщение в канале на весь аукцион.
Оно создаётся при /start_join_phase и затем только редактируется —
при входе игрока, при ставке, при тике таймера, при завершении/отмене.
Новые сообщения в канал не отправляются.

Все операции, меняющие состояние (старт набора, ставка, активация,
завершение, отмена), защищены одним asyncio.Lock — это исключает
гонки при одновременных действиях нескольких пользователей.
"""
import asyncio
import logging
import time
from dataclasses import dataclass
from typing import Optional

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest

import config
import texts.ru as t
from database.db import Database
from keyboards.inline import bid_keyboard, empty_keyboard, join_keyboard
from services.payment_service import PaymentService

logger = logging.getLogger(__name__)


class AuctionError(Exception):
    """Ошибка бизнес-логики с готовым текстом для администратора."""


@dataclass
class BidResult:
    success: bool
    message: str = ""


class AuctionService:
    def __init__(self, bot: Bot, db: Database, payment_service: PaymentService, channel_id: int):
        self.bot = bot
        self.db = db
        self.payment_service = payment_service
        self.channel_id = channel_id

        self._tick_task: Optional[asyncio.Task] = None
        self._lock = asyncio.Lock()
        self._last_bid_ts: dict[int, float] = {}
        self._bot_username: Optional[str] = None

    def clear_cooldowns(self) -> None:
        self._last_bid_ts.clear()

    async def get_bot_username(self) -> str:
        if not self._bot_username:
            me = await self.bot.get_me()
            self._bot_username = me.username
        return self._bot_username

    # ================================================================== #
    # Создание аукциона
    # ================================================================== #
    async def create_auction(
        self,
        item_name: str,
        entry_fee: int,
        max_players: int,
        min_players: int,
        starting_price: int,
        bid_step: int,
        auction_timer: int,
        join_duration: int,
    ) -> int:
        current = await self.db.get_current_auction()
        if current:
            raise AuctionError(t.ERR_AUCTION_EXISTS)
        return await self.db.create_auction(
            item_name, entry_fee, max_players, min_players,
            starting_price, bid_step, auction_timer, join_duration,
        )

    # ================================================================== #
    # Фаза набора участников
    # ================================================================== #
    async def start_join_phase(self) -> None:
        async with self._lock:
            auction = await self.db.get_current_auction()
            if not auction or auction["status"] != "created":
                raise AuctionError(t.ERR_NO_CREATED_AUCTION)

            join_ends_at = time.time() + auction["join_duration"]
            await self.db.set_join_phase(auction["auction_id"], join_ends_at)
            auction = await self.db.get_auction(auction["auction_id"])

            username = await self.get_bot_username()
            text = self._render_join_text(auction, [])
            msg = await self.bot.send_message(self.channel_id, text, reply_markup=join_keyboard(username))
            await self.db.set_channel_message_id(auction["auction_id"], msg.message_id)

            self._schedule_tick(self._run_join_ticker, auction["auction_id"])

    async def notify_participant_joined(self, auction_id: int) -> None:
        """Вызывается из хендлера оплаты — обновляет список игроков в живом сообщении."""
        auction = await self.db.get_auction(auction_id)
        if auction and auction["status"] == "join_phase":
            await self._refresh_join_message(auction)

    async def force_start_auction(self) -> None:
        async with self._lock:
            auction = await self.db.get_current_auction()
            if not auction or auction["status"] != "join_phase":
                raise AuctionError(t.ERR_NOT_IN_JOIN_PHASE)
            players = await self.db.get_participants(auction["auction_id"])
            if len(players) < auction["min_players"]:
                raise AuctionError(t.ERR_NOT_ENOUGH_PLAYERS)
            await self._activate_auction(auction["auction_id"])

    # ================================================================== #
    # Ставки
    # ================================================================== #
    async def process_bid(self, auction_id: int, user_id: int, username: str) -> BidResult:
        async with self._lock:
            auction = await self.db.get_auction(auction_id)
            if not auction or auction["status"] != "active":
                return BidResult(False, t.ERR_AUCTION_NOT_ACTIVE)

            if not await self.db.is_participant(auction_id, user_id):
                return BidResult(False, t.ERR_NOT_PARTICIPANT)

            now = time.monotonic()
            last = self._last_bid_ts.get(user_id, 0.0)
            if now - last < config.BID_COOLDOWN_SECONDS:
                return BidResult(False, t.ERR_COOLDOWN)

            if user_id == auction["highest_bidder_id"]:
                return BidResult(False, t.ERR_ALREADY_HIGHEST)

            self._last_bid_ts[user_id] = now

            previous_bidder_id = auction["highest_bidder_id"]
            new_price = auction["current_price"] + auction["bid_step"]
            ends_at = time.time() + auction["auction_timer"]

            await self.db.place_bid(auction_id, user_id, username, new_price, ends_at)
            auction = await self.db.get_auction(auction_id)

            self._schedule_tick(self._run_auction_ticker, auction_id)
            await self._refresh_active_message(auction)

            if previous_bidder_id and previous_bidder_id != user_id:
                await self._notify_outbid(previous_bidder_id)

            return BidResult(True)

    async def _notify_outbid(self, user_id: int) -> None:
        try:
            await self.bot.send_message(user_id, t.OUTBID_NOTICE)
        except Exception:
            pass  # пользователь мог заблокировать бота — не критично

    # ================================================================== #
    # Завершение / отмена
    # ================================================================== #
    async def end_auction(self, auction_id: int) -> bool:
        async with self._lock:
            auction = await self.db.get_auction(auction_id)
            if not auction or auction["status"] != "active":
                return False
            self._cancel_tick()
            await self.db.finish_auction(auction_id)
            auction = await self.db.get_auction(auction_id)

            if auction["highest_bidder_id"]:
                text = t.LIVE_FINISHED.format(
                    item=auction["item_name"],
                    winner=auction["highest_bidder_username"],
                    price=auction["current_price"],
                )
            else:
                text = t.LIVE_FINISHED_NO_BIDS.format(item=auction["item_name"])

            await self._safe_edit(auction, text, empty_keyboard())
            await self._notify_admin_result(auction)
            return True

    async def cancel_auction(self, auction_id: int) -> int:
        async with self._lock:
            auction = await self.db.get_auction(auction_id)
            if not auction or auction["status"] in ("finished", "cancelled"):
                raise AuctionError(t.ERR_NOTHING_TO_CANCEL)
            return await self._cancel_internal(auction_id, reason="admin")

    async def _cancel_internal(self, auction_id: int, reason: str) -> int:
        """Вызывать только когда self._lock уже захвачен."""
        self._cancel_tick()
        refunded = await self._refund_all(auction_id)
        await self.db.cancel_auction(auction_id)
        auction = await self.db.get_auction(auction_id)

        if auction["channel_message_id"]:
            if reason == "not_enough_players":
                text = t.LIVE_CANCELLED_AUTO.format(item=auction["item_name"])
            elif refunded > 0:
                text = t.LIVE_CANCELLED_ADMIN_REFUNDED.format(item=auction["item_name"])
            else:
                text = t.LIVE_CANCELLED_ADMIN.format(item=auction["item_name"])
            await self._safe_edit(auction, text, empty_keyboard())
        return refunded

    async def _refund_all(self, auction_id: int) -> int:
        participants = await self.db.get_participants(auction_id)
        refunded = 0
        for p in participants:
            if p["refunded"] or not p["charge_id"]:
                continue
            ok = await self.payment_service.refund(p["user_id"], p["charge_id"])
            if ok:
                await self.db.mark_refunded(auction_id, p["user_id"])
                refunded += 1
            else:
                await self._notify_admins(t.ADMIN_REFUND_FAILED.format(user_id=p["user_id"]))
        return refunded

    async def _notify_admin_result(self, auction: dict) -> None:
        if auction["highest_bidder_id"]:
            text = t.ADMIN_RESULT_WINNER.format(
                item=auction["item_name"],
                username=auction["highest_bidder_username"],
                user_id=auction["highest_bidder_id"],
                price=auction["current_price"],
            )
        else:
            text = t.ADMIN_RESULT_NO_BIDS.format(item=auction["item_name"])
        await self._notify_admins(text)

    async def _notify_admins(self, text: str) -> None:
        for admin_id in config.ADMIN_IDS:
            try:
                await self.bot.send_message(admin_id, text)
            except Exception:
                pass

    # ================================================================== #
    # Внутреннее: активация и тикающие таймеры
    # ================================================================== #
    async def _activate_auction(self, auction_id: int) -> None:
        """Вызывать только когда self._lock уже захвачен."""
        auction = await self.db.get_auction(auction_id)
        ends_at = time.time() + auction["auction_timer"]
        await self.db.activate_auction(auction_id, ends_at)
        self.clear_cooldowns()

        auction = await self.db.get_auction(auction_id)
        await self._refresh_active_message(auction)
        self._schedule_tick(self._run_auction_ticker, auction_id)

    async def _finish_join_phase(self, auction_id: int) -> None:
        async with self._lock:
            auction = await self.db.get_auction(auction_id)
            if not auction or auction["status"] != "join_phase":
                return
            players = await self.db.get_participants(auction_id)
            if len(players) >= auction["min_players"]:
                await self._activate_auction(auction_id)
            else:
                await self._cancel_internal(auction_id, reason="not_enough_players")

    def _schedule_tick(self, coro_func, auction_id: int) -> None:
        self._cancel_tick()
        self._tick_task = asyncio.create_task(coro_func(auction_id))

    def _cancel_tick(self) -> None:
        if self._tick_task and not self._tick_task.done():
            self._tick_task.cancel()

    async def _run_join_ticker(self, auction_id: int) -> None:
        try:
            while True:
                auction = await self.db.get_auction(auction_id)
                if not auction or auction["status"] != "join_phase":
                    return
                remaining = auction["join_ends_at"] - time.time()
                if remaining <= 0:
                    await self._finish_join_phase(auction_id)
                    return
                await self._refresh_join_message(auction)
                await asyncio.sleep(min(config.LIVE_TICK_SECONDS, remaining))
        except asyncio.CancelledError:
            pass

    async def _run_auction_ticker(self, auction_id: int) -> None:
        try:
            while True:
                auction = await self.db.get_auction(auction_id)
                if not auction or auction["status"] != "active":
                    return
                remaining = auction["ends_at"] - time.time()
                if remaining <= 0:
                    await self.end_auction(auction_id)
                    return
                await self._refresh_active_message(auction)
                await asyncio.sleep(min(config.LIVE_TICK_SECONDS, remaining))
        except asyncio.CancelledError:
            pass

    # ================================================================== #
    # Рендер живого сообщения
    # ================================================================== #
    async def _refresh_join_message(self, auction: dict) -> None:
        players = await self.db.get_participants(auction["auction_id"])
        text = self._render_join_text(auction, players)
        username = await self.get_bot_username()
        await self._safe_edit(auction, text, join_keyboard(username))

    async def _refresh_active_message(self, auction: dict) -> None:
        players = await self.db.get_participants(auction["auction_id"])
        text = self._render_active_text(auction, len(players))
        await self._safe_edit(auction, text, bid_keyboard(auction["auction_id"]))

    def _render_join_text(self, auction: dict, players: list) -> str:
        remaining = max(0, int(auction["join_ends_at"] - time.time()))
        if players:
            players_block = "\n".join(f"{i}. {p['username']}" for i, p in enumerate(players, start=1))
        else:
            players_block = "—"
        return t.LIVE_JOIN.format(
            item=auction["item_name"],
            entry_fee=auction["entry_fee"],
            current=len(players),
            max=auction["max_players"],
            players=players_block,
            time_left=remaining,
        )

    def _render_active_text(self, auction: dict, players_count: int) -> str:
        remaining = max(0, int(auction["ends_at"] - time.time()))
        return t.LIVE_ACTIVE.format(
            item=auction["item_name"],
            current=players_count,
            max=auction["max_players"],
            price=auction["current_price"],
            step=auction["bid_step"],
            last_bidder=auction["highest_bidder_username"] or "—",
            time_left=remaining,
        )

    async def _safe_edit(self, auction: dict, text: str, keyboard) -> None:
        if not auction.get("channel_message_id"):
            return
        try:
            await self.bot.edit_message_text(
                chat_id=self.channel_id,
                message_id=auction["channel_message_id"],
                text=text,
                reply_markup=keyboard,
            )
        except TelegramBadRequest as e:
            if "message is not modified" not in str(e).lower():
                logger.warning("Не удалось отредактировать сообщение: %s", e)
        except Exception:
            logger.exception("Ошибка при редактировании живого сообщения")
