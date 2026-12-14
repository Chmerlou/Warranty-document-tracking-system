"""Тесты именованных маршрутов гарантий."""

import pytest
from django.urls import resolve, reverse


@pytest.mark.parametrize(
    ("route_name", "expected_url_name"),
    [
        ("warranties:list", "list"),
        ("warranties:create", "create"),
        ("warranties:search", "search"),
        ("warranties:statistics", "statistics"),
    ],
)
def test_static_warranty_routes_resolve(route_name, expected_url_name):
    match = resolve(reverse(route_name))

    assert match.namespace == "warranties"
    assert match.url_name == expected_url_name


def test_document_routes_resolve_with_slug(warranty_document):
    for route_name in ("detail", "update", "annul"):
        match = resolve(
            reverse(
                f"warranties:{route_name}",
                args=[warranty_document.slug],
            )
        )
        assert match.url_name == route_name
