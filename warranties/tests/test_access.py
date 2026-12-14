"""Тесты разграничения доступа между владельцами документов."""

import pytest
from django.urls import reverse


@pytest.mark.parametrize(
    "route_name",
    ["warranties:list", "warranties:create", "warranties:search"],
)
def test_anonymous_user_is_redirected_to_login(client, route_name):
    response = client.get(reverse(route_name))

    assert response.status_code == 302
    assert response.url.startswith(reverse("users:login"))


def test_user_list_contains_only_owned_documents(
    authenticated_client,
    warranty_document,
    another_document,
):
    response = authenticated_client.get(reverse("warranties:list"))
    content = response.content.decode()

    assert warranty_document.doc_number in content
    assert another_document.doc_number not in content


def test_user_cannot_open_or_edit_another_users_document(
    authenticated_client,
    another_document,
):
    detail_response = authenticated_client.get(
        another_document.get_absolute_url()
    )
    update_response = authenticated_client.get(
        reverse("warranties:update", args=[another_document.slug])
    )

    assert detail_response.status_code == 404
    assert update_response.status_code == 404


def test_user_cannot_annul_another_users_document(
    authenticated_client,
    another_document,
):
    response = authenticated_client.post(
        reverse("warranties:annul", args=[another_document.slug])
    )
    another_document.refresh_from_db()

    assert response.status_code == 404
    assert another_document.state == another_document.State.VALID
