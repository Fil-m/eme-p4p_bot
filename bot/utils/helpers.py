"""
Utility functions for the bot.
"""

import secrets
import string
from typing import Optional
from datetime import datetime


def generate_invite_code(length: int = 8) -> str:
    """
    Generate a random invite code for a project.
    
    Args:
        length: Length of the code (default 8)
    
    Returns:
        Random string of uppercase letters and digits
    """
    alphabet = string.ascii_uppercase + string.digits
    # Exclude confusing characters
    alphabet = alphabet.replace('O', '').replace('0', '').replace('I', '').replace('1', '')
    return ''.join(secrets.choice(alphabet) for _ in range(length))


def format_quantity(quantity: float, unit: str) -> str:
    """
    Format quantity with unit in Ukrainian.
    
    Args:
        quantity: Numeric quantity
        unit: Unit name (e.g., 'кг', 'шт', 'л')
    
    Returns:
        Formatted string like "3 кг" or "1.5 л"
    """
    # Remove trailing zeros and decimal point if not needed
    if quantity % 1 == 0:
        return f"{int(quantity)} {unit}"
    else:
        return f"{quantity:.2f} {unit}".rstrip('0').rstrip('.')


def format_money(amount: float) -> str:
    """
    Format money amount in Ukrainian hryvnia.
    
    Args:
        amount: Money amount
    
    Returns:
        Formatted string like "100 грн" or "150.50 грн"
    """
    if amount % 1 == 0:
        return f"{int(amount)} грн"
    else:
        return f"{amount:.2f} грн"


def format_datetime(dt: Optional[datetime], format_str: str = "%d.%m.%Y %H:%M") -> str:
    """
    Format datetime in Ukrainian format.
    
    Args:
        dt: Datetime object
        format_str: Format string (default DD.MM.YYYY HH:MM)
    
    Returns:
        Formatted string or "Не вказано" if None
    """
    if dt is None:
        return "Не вказано"
    return dt.strftime(format_str)


def truncate_text(text: str, max_length: int = 100, suffix: str = "...") -> str:
    """
    Truncate text if it exceeds max_length.
    
    Args:
        text: Text to truncate
        max_length: Maximum length
        suffix: Suffix to add if truncated
    
    Returns:
        Truncated text with suffix if needed
    """
    if len(text) <= max_length:
        return text
    return text[:max_length - len(suffix)] + suffix


def escape_markdown(text: str) -> str:
    """
    Escape special characters for Telegram MarkdownV2.
    
    Args:
        text: Text to escape
    
    Returns:
        Escaped text safe for MarkdownV2
    """
    special_chars = ['_', '*', '[', ']', '(', ')', '~', '`', '>', '#', '+', '-', '=', '|', '{', '}', '.', '!']
    for char in special_chars:
        text = text.replace(char, f'\\{char}')
    return text


def calculate_percentage(part: float, total: float) -> int:
    """
    Calculate percentage.
    
    Args:
        part: Part value
        total: Total value
    
    Returns:
        Percentage as integer (0-100)
    """
    if total == 0:
        return 0
    return int((part / total) * 100)
