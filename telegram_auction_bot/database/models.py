"""
Простые dataclass-модели — отражают строки таблиц БД.
Используются опционально, для удобства и подсказок типов.
"""
from dataclasses import dataclass
from typing import Optional


@dataclass
class Round:
    round_id: int
    status: str
    max_players: int
    created_at: str


@dataclass
class Participant:
    round_id: int
    user_id: int
    username: Optional[str]
    joined_at: str


@dataclass
class AuctionState:
    round_id: Optional[int]
    current_price: Optional[int]
    step: Optional[int]
    starting_price: Optional[int]
    timer_seconds: Optional[int]
    last_bidder_id: Optional[int]
    last_bidder_username: Optional[str]
    bids_count: int
    status: str


@dataclass
class Winner:
    id: int
    round_id: int
    user_id: int
    username: Optional[str]
    price: int
    won_at: str
    payout_sent: bool
