"""Пользовательская модель проекта."""

from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Учётная запись со специальным именем для интерфейса."""

    name = models.CharField(max_length=150, verbose_name="Отображаемое имя")

    REQUIRED_FIELDS = ["email", "name"]

    def __str__(self):
        return self.name or self.username

    class Meta:
        verbose_name = "Пользователь"
        verbose_name_plural = "Пользователи"
