"""Только пользователи из config.ADMIN_IDS проходят дальше."""
from aiogram.filters import BaseFilter
from aiogram.types import TelegramObject

import config


class IsAdmin(BaseFilter):
    async def __call__(self, event: TelegramObject) -> bool:
        user = getattr(event, "from_user", None)
        return bool(user) and user.id in config.ADMIN_IDS
