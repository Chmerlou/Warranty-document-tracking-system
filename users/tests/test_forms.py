"""Тесты форм регистрации и профиля."""

from users.forms import CustomUserCreationForm, UserProfileForm


def test_registration_form_creates_user_with_hashed_password(db):
    form = CustomUserCreationForm(
        {
            "username": "registered",
            "name": "Новый пользователь",
            "email": "registered@example.com",
            "password1": "ReliablePass-2026",
            "password2": "ReliablePass-2026",
        }
    )

    assert form.is_valid(), form.errors
    created_user = form.save()
    assert created_user.check_password("ReliablePass-2026")


def test_registration_form_rejects_duplicate_email(user):
    form = CustomUserCreationForm(
        {
            "username": "another-login",
            "name": "Другой пользователь",
            "email": user.email.upper(),
            "password1": "ReliablePass-2026",
            "password2": "ReliablePass-2026",
        }
    )

    assert not form.is_valid()
    assert "email" in form.errors


def test_profile_form_does_not_allow_username_changes(user):
    form = UserProfileForm(instance=user)

    assert set(form.fields) == {"name", "email"}
