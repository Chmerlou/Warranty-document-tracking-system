"""Тесты форм гарантийных документов."""

from datetime import timedelta

import pytest
from django.utils import timezone

from warranties.forms import WarrantyDocumentForm, WarrantyFilterForm


@pytest.fixture
def valid_form_data(client_record, product, seller):
    today = timezone.localdate()
    return {
        "doc_number": "test-form-001",
        "client": client_record.pk,
        "product": product.pk,
        "seller": seller.pk,
        "start_date": today,
        "warranty_months": 12,
        "end_date": today + timedelta(days=365),
    }


def test_document_form_accepts_valid_data_and_normalizes_number(
    valid_form_data,
):
    form = WarrantyDocumentForm(valid_form_data)

    assert form.is_valid(), form.errors
    assert form.save().doc_number == "TEST-FORM-001"


def test_document_form_rejects_future_start_date(valid_form_data):
    valid_form_data["start_date"] = timezone.localdate() + timedelta(days=1)
    form = WarrantyDocumentForm(valid_form_data)

    assert not form.is_valid()
    assert "start_date" in form.errors


def test_document_form_rejects_invalid_date_range(valid_form_data):
    valid_form_data["end_date"] = valid_form_data["start_date"]
    form = WarrantyDocumentForm(valid_form_data)

    assert not form.is_valid()
    assert "__all__" in form.errors


def test_document_form_rejects_existing_number(
    valid_form_data,
    warranty_document,
):
    valid_form_data["doc_number"] = warranty_document.doc_number.lower()
    form = WarrantyDocumentForm(valid_form_data)

    assert not form.is_valid()
    assert "doc_number" in form.errors


def test_filter_form_rejects_unknown_status():
    form = WarrantyFilterForm({"status": "not-a-status"})

    assert not form.is_valid()
    assert "status" in form.errors
