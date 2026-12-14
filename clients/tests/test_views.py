"""Тесты страниц клиентов."""

from django.urls import reverse


def test_client_list_displays_created_client(client, client_record):
    response = client.get(reverse("clients:list"))

    assert response.status_code == 200
    assert client_record.name in response.content.decode()


def test_client_detail_shows_only_documents_available_to_user(
    authenticated_client,
    client_record,
    warranty_document,
    another_document,
):
    response = authenticated_client.get(
        reverse("clients:detail", args=[client_record.pk])
    )
    content = response.content.decode()

    assert response.status_code == 200
    assert warranty_document.doc_number in content
    assert another_document.doc_number not in content
