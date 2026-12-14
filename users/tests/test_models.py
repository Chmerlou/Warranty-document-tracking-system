"""Тесты пользовательской модели."""


def test_user_password_is_hashed(user):
    assert user.password != "ReliablePass-2026"
    assert user.check_password("ReliablePass-2026")


def test_user_string_uses_display_name(user):
    assert str(user) == "Тестовый пользователь"
