"""Тесты маршрутов пользовательской подсистемы."""

import pytest
from django.urls import resolve, reverse


@pytest.mark.parametrize(
    "route_name",
    [
        "login",
        "logout",
        "register",
        "register_done",
        "profile",
        "password_change",
        "password_reset",
    ],
)
def test_user_routes_resolve_in_users_namespace(route_name):
    match = resolve(reverse(f"users:{route_name}"))

    assert match.namespace == "users"
    assert match.url_name == route_name
