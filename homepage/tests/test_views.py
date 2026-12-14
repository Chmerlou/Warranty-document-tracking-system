"""Тесты главной страницы."""

from django.urls import reverse


def test_homepage_opens_and_displays_registry_summary(client, db):
    response = client.get(reverse("homepage:index"))

    assert response.status_code == 200
    assert response.context["document_count"] == 0
    assert "Гарантийные документы под контролем" in response.content.decode()
