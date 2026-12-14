"""Тесты моделей и пользовательского QuerySet гарантий."""

from django.utils import timezone

from warranties.models import WarrantyDocument


def test_document_creation_preserves_relations_and_owner(
    warranty_document,
    user,
    client_record,
    product,
    seller,
):
    assert warranty_document.pk is not None
    assert warranty_document.owner == user
    assert warranty_document.client == client_record
    assert warranty_document.product == product
    assert warranty_document.seller == seller


def test_queryset_methods_separate_document_states(
    warranty_document,
    annulled_document,
    expired_document,
):
    assert list(WarrantyDocument.objects.active()) == [warranty_document]
    assert list(WarrantyDocument.objects.annulled()) == [annulled_document]
    assert list(WarrantyDocument.objects.expired()) == [expired_document]


def test_queryset_filters_documents_by_end_date(warranty_document):
    result = WarrantyDocument.objects.ending_on(warranty_document.end_date)

    assert list(result) == [warranty_document]


def test_generated_field_marks_long_warranty_as_extended(another_document):
    another_document.refresh_from_db()

    assert another_document.warranty_months == 24
    assert another_document.is_extended_warranty is True


def test_annulled_document_does_not_report_active_status(annulled_document):
    assert annulled_document.end_date > timezone.localdate()
    assert annulled_document.status == "Документ аннулирован"
