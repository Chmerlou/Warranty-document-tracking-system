"""Тесты основных представлений гарантийного реестра."""

from datetime import timedelta

from django.urls import reverse
from django.utils import timezone

from warranties.models import WarrantyDocument


def test_document_list_uses_fixture_and_standard_pagination(
    authenticated_client,
    warranty_document,
):
    response = authenticated_client.get(reverse("warranties:list"))

    assert response.status_code == 200
    assert response.context["paginator"].per_page == 5
    assert warranty_document.doc_number in response.content.decode()


def test_document_detail_displays_related_names(
    authenticated_client,
    warranty_document,
):
    response = authenticated_client.get(warranty_document.get_absolute_url())
    content = response.content.decode()

    assert response.status_code == 200
    assert warranty_document.client.name in content
    assert warranty_document.seller.name in content


def test_create_view_assigns_authenticated_owner(
    authenticated_client,
    user,
    client_record,
    product,
    seller,
):
    response = authenticated_client.post(
        reverse("warranties:create"),
        {
            "doc_number": "VIEW-CREATE-001",
            "client": client_record.pk,
            "product": product.pk,
            "seller": seller.pk,
            "start_date": timezone.localdate(),
            "warranty_months": 12,
            "end_date": timezone.localdate() + timedelta(days=365),
        },
    )
    document = WarrantyDocument.objects.get(doc_number="VIEW-CREATE-001")

    assert response.status_code == 302
    assert document.owner == user


def test_statistics_remains_public(client, warranty_document):
    response = client.get(reverse("warranties:statistics"))

    assert response.status_code == 200
    assert "Документы по статусам" in response.content.decode()
