"""Проверки Django Forms гарантийного реестра."""

from datetime import timedelta

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.utils import timezone

from clients.models import Client
from warranties.forms import WarrantyDocumentForm, WarrantyFilterForm
from warranties.models import Product, Seller, WarrantyDocument


class WarrantyFormsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.client_record = Client.objects.create(name="Иванов Иван")
        cls.product = Product.objects.create(name="Ноутбук")
        cls.seller = Seller.objects.create(name="ООО Продавец")

    def form_data(self, **overrides):
        today = timezone.localdate()
        data = {
            "doc_number": "wrt-2026-101",
            "client": self.client_record.pk,
            "product": self.product.pk,
            "seller": self.seller.pk,
            "start_date": today,
            "warranty_months": 12,
            "end_date": today + timedelta(days=365),
        }
        data.update(overrides)
        return data

    def test_filter_form_converts_client_to_model_instance(self):
        form = WarrantyFilterForm(
            {
                "q": "ноутбук",
                "status": "active",
                "client": self.client_record.pk,
                "sort": "product",
            }
        )

        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data["client"], self.client_record)

    def test_filter_form_rejects_unknown_choice_without_exception(self):
        form = WarrantyFilterForm({"status": "unknown", "client": "invalid"})

        self.assertFalse(form.is_valid())
        self.assertIn("status", form.errors)
        self.assertIn("client", form.errors)

    def test_model_form_normalizes_number_and_saves_document(self):
        form = WarrantyDocumentForm(self.form_data())

        self.assertTrue(form.is_valid(), form.errors)
        document = form.save()
        self.assertEqual(document.doc_number, "WRT-2026-101")

    def test_model_form_rejects_future_start_date(self):
        form = WarrantyDocumentForm(
            self.form_data(start_date=timezone.localdate() + timedelta(days=1))
        )

        self.assertFalse(form.is_valid())
        self.assertIn("start_date", form.errors)

    def test_model_form_rejects_invalid_date_range(self):
        today = timezone.localdate()
        form = WarrantyDocumentForm(
            self.form_data(start_date=today, end_date=today)
        )

        self.assertFalse(form.is_valid())
        self.assertIn("__all__", form.errors)

    def test_model_form_rejects_duplicate_document_number(self):
        WarrantyDocument.objects.create(
            doc_number="WRT-2026-101",
            client=self.client_record,
            product=self.product,
            seller=self.seller,
            start_date=timezone.localdate(),
            warranty_months=12,
            end_date=timezone.localdate() + timedelta(days=365),
        )
        form = WarrantyDocumentForm(self.form_data())

        self.assertFalse(form.is_valid())
        self.assertIn("doc_number", form.errors)

    def test_model_form_rejects_file_that_is_not_an_image(self):
        invalid_scan = SimpleUploadedFile(
            "scan.png",
            b"not an image",
            content_type="image/png",
        )
        form = WarrantyDocumentForm(
            self.form_data(),
            files={"scan_image": invalid_scan},
        )

        self.assertFalse(form.is_valid())
        self.assertIn("scan_image", form.errors)
