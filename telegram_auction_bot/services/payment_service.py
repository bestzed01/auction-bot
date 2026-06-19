"""
Telegram Stars: выставление инвойса и возврат.

currency="XTR", provider_token="" — обязательное значение для звёзд,
отдельный платёжный провайдер не подключается.
"""
import logging

from aiogram import Bot
from aiogram.types import LabeledPrice

logger = logging.getLogger(__name__)


class PaymentService:
    def __init__(self, bot: Bot):
        self.bot = bot

    async def send_entry_invoice(self, chat_id: int, entry_fee: int, item_name: str) -> None:
        await self.bot.send_invoice(
            chat_id=chat_id,
            title="Вход в аукцион",
            description=f"{item_name}. Вход: {entry_fee} ⭐.",
            payload="auction_entry_fee",
            currency="XTR",
            prices=[LabeledPrice(label="Вход", amount=entry_fee)],
            provider_token="",
        )

    async def refund(self, user_id: int, charge_id: str) -> bool:
        try:
            await self.bot.refund_star_payment(user_id=user_id, telegram_payment_charge_id=charge_id)
            return True
        except Exception:
            logger.exception("Возврат не выполнен: user_id=%s charge_id=%s", user_id, charge_id)
            return False
