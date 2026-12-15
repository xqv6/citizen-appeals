from datetime import date

import pytest

from app.models import Appeal, Status
from app.validators import (
    ValidationError,
    parse_date,
    require_text,
    validate_contact,
    validate_deadline,
    validate_status,
)


def test_require_text_rejects_empty_value():
    with pytest.raises(ValidationError):
        require_text("   ", "Текст обращения", 100)


def test_require_text_strips_spaces_and_rejects_too_long_value():
    assert require_text("  Иванов  ", "ФИО", 100) == "Иванов"
    with pytest.raises(ValidationError):
        require_text("а" * 101, "ФИО", 100)


@pytest.mark.parametrize("contact", ["citizen@mail.ru", "+7 (999) 123-45-67", "89991234567"])
def test_validate_contact_accepts_email_and_phone(contact):
    assert validate_contact(contact) == contact


@pytest.mark.parametrize("contact", ["просто текст", "12", "mail@"])
def test_validate_contact_rejects_wrong_format(contact):
    with pytest.raises(ValidationError):
        validate_contact(contact)


def test_parse_date_accepts_iso_format_and_rejects_other_formats():
    assert parse_date("2026-12-15", "Дата") == date(2026, 12, 15)
    with pytest.raises(ValidationError):
        parse_date("15.12.2026", "Дата")


def test_validate_deadline_rejects_deadline_before_creation():
    with pytest.raises(ValidationError):
        validate_deadline(date(2026, 12, 15), date(2026, 12, 1))


def test_validate_status_rejects_unknown_status():
    assert validate_status("В работе") == Status.IN_PROGRESS
    with pytest.raises(ValidationError):
        validate_status("Закрыто")


def test_appeal_is_overdue_only_when_not_done_and_past_deadline():
    appeal = Appeal(
        id=1,
        citizen_name="Петров",
        contact="petrov@mail.ru",
        text="Текст",
        category_id=1,
        status=Status.IN_PROGRESS,
        created_date=date(2026, 12, 1),
        deadline=date(2026, 12, 31),
    )
    assert appeal.is_overdue(date(2027, 1, 1)) is True
    appeal.status = Status.DONE
    assert appeal.is_overdue(date(2027, 1, 1)) is False
