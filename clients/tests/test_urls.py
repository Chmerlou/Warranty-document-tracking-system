"""Тесты маршрутов приложения клиентов."""

from django.urls import resolve, reverse


def test_client_routes_have_expected_names(client_record):
    list_match = resolve(reverse("clients:list"))
    detail_match = resolve(reverse("clients:detail", args=[client_record.pk]))

    assert (list_match.namespace, list_match.url_name) == ("clients", "list")
    assert (detail_match.namespace, detail_match.url_name) == (
        "clients",
        "detail",
    )
