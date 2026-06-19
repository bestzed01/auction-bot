# -*- coding: utf-8 -*-
"""
Все тексты системы. Стиль: сухой, короткий, без лишних слов.
"""

# ---------- пользователь ----------

START_TEXT = (
    "Система аукционов.\n"
    "Участие открывается через канал.\n"
    "Нажмите «Войти» под сообщением аукциона, когда откроется набор."
)

STATUS_NONE = "Нет активного аукциона."
STATUS_CREATED = "Аукцион создан. Набор не открыт."
STATUS_JOIN = "Набор: {current}/{max}.\nОсталось: {time_left} сек."
STATUS_ACTIVE = "Цена: {price} ⭐\nЛидер: {leader}\nОсталось: {time_left} сек."
STATUS_FINISHED = "Аукцион завершен."
STATUS_CANCELLED = "Аукцион отменен."

JOIN_CLOSED = "Набор закрыт."
JOIN_ALREADY = "Вы уже участвуете."
JOIN_FULL = "Мест нет."
JOIN_CONFIRMED = "Оплата получена. Вы участник."
PAYMENT_BUT_CLOSED = "Оплата получена, набор уже закрыт. Обратитесь к администратору."

OUTBID_NOTICE = "Твоя ставка перебита."

# ---------- ставки: ошибки ----------

ERR_AUCTION_NOT_ACTIVE = "Аукцион не активен."
ERR_NOT_PARTICIPANT = "Вы не участник."
ERR_COOLDOWN = "Слишком часто."
ERR_ALREADY_HIGHEST = "Вы уже лидируете."

# ---------- живое сообщение в канале ----------

LIVE_JOIN = (
    "АУКЦИОН\n\n"
    "Лот: {item}\n\n"
    "Вход: {entry_fee} ⭐\n"
    "Игроки ({current}/{max}):\n"
    "{players}\n\n"
    "Набор: {time_left} сек"
)

LIVE_ACTIVE = (
    "⚔️ АУКЦИОН\n\n"
    "Лот: {item}\n"
    "Игроки: {current}/{max}\n\n"
    "Цена: {price} ⭐\n"
    "Шаг: +{step} ⭐\n"
    "Лидер: {last_bidder}\n\n"
    "Осталось: {time_left} сек"
)

LIVE_FINISHED = (
    "АУКЦИОН ЗАВЕРШЕН\n\n"
    "Лот: {item}\n"
    "Победитель: {winner}\n"
    "Цена: {price} ⭐"
)

LIVE_FINISHED_NO_BIDS = (
    "АУКЦИОН ЗАВЕРШЕН\n\n"
    "Лот: {item}\n"
    "Ставок не было."
)

LIVE_CANCELLED_AUTO = (
    "АУКЦИОН ОТМЕНЕН\n\n"
    "Лот: {item}\n"
    "Недостаточно участников.\n"
    "Средства возвращены."
)

LIVE_CANCELLED_ADMIN_REFUNDED = (
    "АУКЦИОН ОТМЕНЕН\n\n"
    "Лот: {item}\n"
    "Средства возвращены."
)

LIVE_CANCELLED_ADMIN = "АУКЦИОН ОТМЕНЕН\n\nЛот: {item}"

# ---------- админ ----------

ADMIN_USAGE_CREATE = (
    "Использование:\n"
    "/create_auction лот entry_fee max_players min_players start_price bid_step auction_timer join_duration\n"
    "Пробел в названии лота — заменить на _\n"
    "Пример: /create_auction Золотые_часы 15 10 3 100 10 20 60"
)
ADMIN_INVALID_NUMBERS = "Все числовые параметры — положительные целые."
ADMIN_MIN_GT_MAX = "min_players не может быть больше max_players."
ADMIN_CREATED = "Аукцион #{id} создан.\nЛот: {item}\nДалее: /start_join_phase"

ERR_AUCTION_EXISTS = "Есть незавершенный аукцион. Завершите или отмените его."
ERR_NO_CREATED_AUCTION = "Нет созданного аукциона. Используйте /create_auction."
ADMIN_JOIN_PHASE_STARTED = "Набор открыт."

ERR_NOT_IN_JOIN_PHASE = "Набор не открыт."
ERR_NOT_ENOUGH_PLAYERS = "Недостаточно игроков."
ADMIN_AUCTION_FORCE_STARTED = "Аукцион запущен."

ADMIN_NO_ACTIVE_AUCTION = "Нет активного аукциона."
ADMIN_AUCTION_ENDED = "Аукцион завершен."

ADMIN_NOTHING_TO_CANCEL = "Нет аукциона для отмены."
ERR_NOTHING_TO_CANCEL = "Нет аукциона для отмены."
ADMIN_CANCELLED = "Аукцион отменен. Возвратов: {refunded}."

ADMIN_NO_PLAYERS = "Нет участников."
ADMIN_PLAYERS_TITLE = "Участники ({count}/{max}):"

ADMIN_RESULT_WINNER = "Лот: {item}\nПобедитель: {username} (id {user_id})\nЦена: {price} ⭐"
ADMIN_RESULT_NO_BIDS = "Лот: {item}\nЗавершен без ставок."

ADMIN_REFUND_FAILED = "Возврат не выполнен: пользователь id {user_id}."
