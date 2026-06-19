"""
Слой данных (SQLite, aiosqlite).

Таблицы:
- users         — все, кто писал боту
- auctions      — раунды аукциона (created -> join_phase -> active -> finished/cancelled)
- participants  — оплатившие вход в конкретный аукцион (+ charge_id для возврата)
- bids          — история ставок (для записи результата)

В системе в любой момент существует не более одного аукциона
со статусом НЕ IN ('finished', 'cancelled') — это и есть «текущий» аукцион.
"""
import sqlite3
from typing import Any, Optional

import aiosqlite

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    username TEXT,
    first_name TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS auctions (
    auction_id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_name TEXT NOT NULL,
    entry_fee INTEGER NOT NULL,
    max_players INTEGER NOT NULL,
    min_players INTEGER NOT NULL,
    starting_price INTEGER NOT NULL,
    bid_step INTEGER NOT NULL,
    auction_timer INTEGER NOT NULL,
    join_duration INTEGER NOT NULL,
    current_price INTEGER NOT NULL,
    highest_bidder_id INTEGER,
    highest_bidder_username TEXT,
    status TEXT NOT NULL DEFAULT 'created',  -- created | join_phase | active | finished | cancelled
    channel_message_id INTEGER,
    join_ends_at REAL,
    ends_at REAL,
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS participants (
    auction_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    username TEXT,
    charge_id TEXT,
    refunded INTEGER NOT NULL DEFAULT 0,
    joined_at TEXT DEFAULT (datetime('now')),
    PRIMARY KEY (auction_id, user_id)
);

CREATE TABLE IF NOT EXISTS bids (
    bid_id INTEGER PRIMARY KEY AUTOINCREMENT,
    auction_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    username TEXT,
    price INTEGER NOT NULL,
    created_at TEXT DEFAULT (datetime('now'))
);
"""


class Database:
    def __init__(self, path: str):
        self.path = path
        self.conn: Optional[aiosqlite.Connection] = None

    async def connect(self) -> None:
        self.conn = await aiosqlite.connect(self.path)
        self.conn.row_factory = aiosqlite.Row
        await self.conn.executescript(SCHEMA)
        await self.conn.commit()

    async def close(self) -> None:
        if self.conn:
            await self.conn.close()

    # ---------------- users ----------------

    async def upsert_user(self, user_id: int, username: Optional[str], first_name: Optional[str]) -> None:
        await self.conn.execute(
            "INSERT INTO users (user_id, username, first_name) VALUES (?, ?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET username=excluded.username, first_name=excluded.first_name",
            (user_id, username, first_name),
        )
        await self.conn.commit()

    # ---------------- auctions ----------------

    async def get_current_auction(self) -> Optional[dict[str, Any]]:
        cur = await self.conn.execute(
            "SELECT * FROM auctions WHERE status NOT IN ('finished', 'cancelled') "
            "ORDER BY auction_id DESC LIMIT 1"
        )
        row = await cur.fetchone()
        return dict(row) if row else None

    async def get_auction(self, auction_id: int) -> Optional[dict[str, Any]]:
        cur = await self.conn.execute("SELECT * FROM auctions WHERE auction_id=?", (auction_id,))
        row = await cur.fetchone()
        return dict(row) if row else None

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
        cur = await self.conn.execute(
            "INSERT INTO auctions ("
            "item_name, entry_fee, max_players, min_players, starting_price, bid_step, "
            "auction_timer, join_duration, current_price, status"
            ") VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'created')",
            (
                item_name,
                entry_fee,
                max_players,
                min_players,
                starting_price,
                bid_step,
                auction_timer,
                join_duration,
                starting_price,
            ),
        )
        await self.conn.commit()
        return cur.lastrowid

    async def set_join_phase(self, auction_id: int, join_ends_at: float) -> None:
        await self.conn.execute(
            "UPDATE auctions SET status='join_phase', join_ends_at=? WHERE auction_id=?",
            (join_ends_at, auction_id),
        )
        await self.conn.commit()

    async def set_channel_message_id(self, auction_id: int, message_id: int) -> None:
        await self.conn.execute(
            "UPDATE auctions SET channel_message_id=? WHERE auction_id=?", (message_id, auction_id)
        )
        await self.conn.commit()

    async def activate_auction(self, auction_id: int, ends_at: float) -> None:
        await self.conn.execute(
            "UPDATE auctions SET status='active', ends_at=? WHERE auction_id=?", (ends_at, auction_id)
        )
        await self.conn.commit()

    async def place_bid(self, auction_id: int, user_id: int, username: str, new_price: int, ends_at: float) -> None:
        await self.conn.execute(
            "UPDATE auctions SET current_price=?, highest_bidder_id=?, highest_bidder_username=?, ends_at=? "
            "WHERE auction_id=?",
            (new_price, user_id, username, ends_at, auction_id),
        )
        await self.conn.execute(
            "INSERT INTO bids (auction_id, user_id, username, price) VALUES (?, ?, ?, ?)",
            (auction_id, user_id, username, new_price),
        )
        await self.conn.commit()

    async def finish_auction(self, auction_id: int) -> None:
        await self.conn.execute("UPDATE auctions SET status='finished' WHERE auction_id=?", (auction_id,))
        await self.conn.commit()

    async def cancel_auction(self, auction_id: int) -> None:
        await self.conn.execute("UPDATE auctions SET status='cancelled' WHERE auction_id=?", (auction_id,))
        await self.conn.commit()

    # ---------------- participants ----------------

    async def add_participant(self, auction_id: int, user_id: int, username: Optional[str], charge_id: str) -> bool:
        try:
            await self.conn.execute(
                "INSERT INTO participants (auction_id, user_id, username, charge_id) VALUES (?, ?, ?, ?)",
                (auction_id, user_id, username, charge_id),
            )
            await self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False

    async def is_participant(self, auction_id: int, user_id: int) -> bool:
        cur = await self.conn.execute(
            "SELECT 1 FROM participants WHERE auction_id=? AND user_id=?", (auction_id, user_id)
        )
        return await cur.fetchone() is not None

    async def get_participants(self, auction_id: int) -> list[dict[str, Any]]:
        cur = await self.conn.execute(
            "SELECT * FROM participants WHERE auction_id=? ORDER BY joined_at", (auction_id,)
        )
        rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def mark_refunded(self, auction_id: int, user_id: int) -> None:
        await self.conn.execute(
            "UPDATE participants SET refunded=1 WHERE auction_id=? AND user_id=?", (auction_id, user_id)
        )
        await self.conn.commit()
