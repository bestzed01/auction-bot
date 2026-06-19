"""
Конфигурация. Все значения — из .env.
"""
import os

from dotenv import load_dotenv

load_dotenv()


def _parse_admin_ids(raw: str) -> list[int]:
    ids = []
    for part in raw.split(","):
        part = part.strip()
        if part:
            ids.append(int(part))
    return ids


BOT_TOKEN: str = os.getenv("BOT_TOKEN", "")
CHANNEL_ID: int = int(os.getenv("CHANNEL_ID", "0"))

# ADMIN_ID: один Telegram ID, либо несколько через запятую.
# Только эти пользователи могут выполнять админ-команды.
ADMIN_IDS: list[int] = _parse_admin_ids(os.getenv("ADMIN_ID", ""))

# Минимальный интервал между ставками одного игрока, сек (анти-спам)
BID_COOLDOWN_SECONDS: float = float(os.getenv("BID_COOLDOWN_SECONDS", "1.5"))

# Частота перерисовки живого сообщения (таймер), сек
LIVE_TICK_SECONDS: float = float(os.getenv("LIVE_TICK_SECONDS", "2"))

DB_PATH: str = os.getenv("DB_PATH", "auction.db")
