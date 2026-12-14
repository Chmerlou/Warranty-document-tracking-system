"""Формы аутентификации, регистрации и профиля."""

from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from .models import User


class LoginForm(AuthenticationForm):
    """Локализованная форма входа."""

    error_messages = {
        "invalid_login": "Неверное имя пользователя или пароль.",
        "inactive": "Эта учётная запись отключена.",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Имя пользователя"
        self.fields["password"].label = "Пароль"


class CustomUserCreationForm(UserCreationForm):
    """Создать пользователя через штатные проверки Django."""

    username = forms.CharField(label="Логин")
    name = forms.CharField(label="Имя для отображения")
    email = forms.EmailField(required=True, label="Электронная почта")

    class Meta:
        model = User
        fields = ("username", "name", "email")

    field_order = ["username", "name", "email", "password1", "password2"]

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                "Пользователь с такой электронной почтой уже существует."
            )
        return email


class UserProfileForm(forms.ModelForm):
    """Изменить только разрешённые данные текущего пользователя."""

    class Meta:
        model = User
        fields = ("name", "email")
        labels = {
            "name": "Имя для отображения",
            "email": "Электронная почта",
        }

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exclude(
            pk=self.instance.pk
        ).exists():
            raise forms.ValidationError(
                "Пользователь с такой электронной почтой уже существует."
            )
        return email
