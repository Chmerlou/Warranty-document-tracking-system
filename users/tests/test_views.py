"""Тесты регистрации, аутентификации и профиля."""

from django.contrib.auth import get_user_model
from django.urls import reverse


def test_registration_redirects_to_confirmation_page(client, db):
    response = client.post(
        reverse("users:register"),
        {
            "username": "view-user",
            "name": "Пользователь представления",
            "email": "view-user@example.com",
            "password1": "ReliablePass-2026",
            "password2": "ReliablePass-2026",
        },
    )

    assert response.status_code == 302
    assert response.url == reverse("users:register_done")
    assert get_user_model().objects.filter(username="view-user").exists()


def test_login_accepts_valid_credentials(client, user):
    response = client.post(
        reverse("users:login"),
        {"username": user.username, "password": "ReliablePass-2026"},
    )

    assert response.status_code == 302
    assert "_auth_user_id" in client.session


def test_logout_requires_post_and_clears_session(client, user):
    client.force_login(user)

    assert client.get(reverse("users:logout")).status_code == 405
    response = client.post(reverse("users:logout"))

    assert response.status_code == 302
    assert "_auth_user_id" not in client.session


def test_profile_requires_authentication(client, db):
    profile_url = reverse("users:profile")
    response = client.get(profile_url)

    assert response.status_code == 302
    assert response.url.startswith(reverse("users:login"))


def test_user_can_update_only_own_profile(authenticated_client, user):
    response = authenticated_client.post(
        reverse("users:profile"),
        {"name": "Обновлённое имя", "email": "updated@example.com"},
    )
    user.refresh_from_db()

    assert response.status_code == 302
    assert user.name == "Обновлённое имя"
    assert user.username == "test_user"
