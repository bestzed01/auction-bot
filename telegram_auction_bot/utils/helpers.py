"""Общие мелкие функции."""
from aiogram.types import User


def display_name(user: User) -> str:
    if user.username:
        return f"@{user.username}"
    return user.full_name
