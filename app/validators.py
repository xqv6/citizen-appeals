import re
from datetime import date, datetime

from app.models import Status

MAX_NAME_LENGTH = 150
MAX_CONTACT_LENGTH = 100
MAX_TEXT_LENGTH = 2000

EMAIL_PATTERN = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
PHONE_PATTERN = re.compile(r"\+?[\d\s()-]+")


class ValidationError(ValueError):
    """Входные данные не прошли проверку."""


def require_text(value, field: str, max_length: int) -> str:
    text = "" if value is None else str(value).strip()
    if not text:
        raise ValidationError(f"Поле «{field}» не может быть пустым")
    if len(text) > max_length:
        raise ValidationError(f"Поле «{field}» не может быть длиннее {max_length} символов")
    return text


def validate_contact(value) -> str:
    contact = require_text(value, "Контакт", MAX_CONTACT_LENGTH)
    is_email = EMAIL_PATTERN.fullmatch(contact) is not None
    is_phone = PHONE_PATTERN.fullmatch(contact) is not None and 10 <= len(re.sub(r"\D", "", contact)) <= 15
    if not (is_email or is_phone):
        raise ValidationError("Контакт должен быть адресом электронной почты или номером телефона")
    return contact


def validate_positive_id(value, field: str) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise ValidationError(f"«{field}» должен быть целым числом")
    if number <= 0:
        raise ValidationError(f"«{field}» должен быть больше нуля")
    return number


def parse_date(value, field: str) -> date:
    try:
        return datetime.strptime(str(value).strip(), "%Y-%m-%d").date()
    except ValueError:
        raise ValidationError(f"«{field}» должна быть в формате ГГГГ-ММ-ДД")


def validate_deadline(created_date: date, deadline: date) -> date:
    if deadline < created_date:
        raise ValidationError("Срок рассмотрения не может быть раньше даты обращения")
    return deadline


def validate_status(value) -> Status:
    try:
        return Status(str(value).strip())
    except ValueError:
        allowed = ", ".join(status.value for status in Status)
        raise ValidationError(f"Статус должен быть одним из: {allowed}")
