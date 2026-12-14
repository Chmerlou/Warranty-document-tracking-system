"""Тесты ORM-моделей, маршрутов и представлений Django."""

import base64
from datetime import date, timedelta
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.db.models.deletion import ProtectedError
from django.test import Client as DjangoTestClient
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import resolve, reverse
from django.views.generic import (
    CreateView,
    DetailView,
    ListView,
    TemplateView,
    UpdateView,
)

from clients.models import Client
from warranties.models import Product, Seller, WarrantyDocument


class WebPageTests(TestCase):
    """Проверить страницы, связи и основные ORM-сценарии проекта."""

    @classmethod
    def setUpTestData(cls) -> None:
        cls.admin_user = get_user_model().objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="test-password",
        )
        cls.client_one = Client.objects.create(name="Иванов Иван Иванович")
        cls.client_two = Client.objects.create(name="Петрова Анна Сергеевна")
        cls.product_one = Product.objects.create(
            name="Ноутбук Lenovo IdeaPad 3"
        )
        cls.product_two = Product.objects.create(
            name="Смартфон Samsung Galaxy A55"
        )
        cls.seller_one = Seller.objects.create(name="ООО «ТехноМир»")
        cls.seller_two = Seller.objects.create(name="ООО «Мобильный мир»")
        today = date.today()
        cls.document_one = WarrantyDocument.objects.create(
            doc_number="WRT-2026-001",
            client=cls.client_one,
            product=cls.product_one,
            seller=cls.seller_one,
            start_date=today - timedelta(days=30),
            warranty_months=24,
            end_date=today + timedelta(days=700),
            owner=cls.admin_user,
        )
        cls.document_two = WarrantyDocument.objects.create(
            doc_number="WRT-2026-002",
            client=cls.client_two,
            product=cls.product_two,
            seller=cls.seller_two,
            start_date=today - timedelta(days=700),
            warranty_months=12,
            end_date=today - timedelta(days=1),
            owner=cls.admin_user,
        )

    def setUp(self) -> None:
        self.client.force_login(self.admin_user)

    def test_homepage_uses_orm_summary(self) -> None:
        response = self.client.get(reverse("homepage:index"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "homepage/index.html")
        self.assertTemplateUsed(response, "base.html")
        self.assertContains(response, "Гарантийные документы под контролем")
        self.assertEqual(response.context["document_count"], 2)
        self.assertEqual(response.context["active_count"], 1)

    def test_pr13_routes_use_class_based_views(self) -> None:
        """Проверить классы представлений, требуемые практической работой."""
        routes_and_classes = (
            (reverse("homepage:index"), TemplateView),
            (reverse("warranties:list"), ListView),
            (
                self.document_one.get_absolute_url(),
                DetailView,
            ),
            (reverse("warranties:create"), CreateView),
            (
                reverse("warranties:update", args=[self.document_one.slug]),
                UpdateView,
            ),
        )

        for url, expected_class in routes_and_classes:
            with self.subTest(url=url):
                view_class = resolve(url).func.view_class
                self.assertTrue(issubclass(view_class, expected_class))

    def test_warranty_list_displays_orm_records(self) -> None:
        response = self.client.get(reverse("warranties:list"))
        self.assertEqual(response.status_code, 200)
        self.assertIsInstance(response.context["documents"][0], dict)
        self.assertContains(response, "Ноутбук Lenovo IdeaPad 3")
        self.assertContains(response, "WRT-2026-001")
        self.assertContains(response, "Найдено документов: 2")

    def test_warranty_detail_uses_select_related(self) -> None:
        with CaptureQueriesContext(connection) as queries:
            response = self.client.get(self.document_one.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Иванов Иван Иванович")
        self.assertContains(response, "ООО «ТехноМир»")
        self.assertLessEqual(len(queries), 4)

    def test_create_form_get_and_valid_post(self) -> None:
        create_url = reverse("warranties:create")
        response = self.client.get(create_url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Новый гарантийный документ")
        self.assertContains(response, "csrfmiddlewaretoken")
        self.assertNotIn("state", response.context["form"].fields)

        response = self.client.post(
            create_url,
            {
                "doc_number": "wrt-2026-003",
                "client": self.client_one.pk,
                "product": self.product_one.pk,
                "seller": self.seller_one.pk,
                "start_date": date.today(),
                "warranty_months": 12,
                "end_date": date.today() + timedelta(days=365),
            },
        )
        document = WarrantyDocument.objects.get(doc_number="WRT-2026-003")
        self.assertRedirects(response, document.get_absolute_url())

    def test_create_form_saves_uploaded_scan(self) -> None:
        image_data = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwC"
            "AAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
        )
        uploaded_scan = SimpleUploadedFile(
            "warranty.png",
            image_data,
            content_type="image/png",
        )
        with TemporaryDirectory() as media_root:
            with self.settings(MEDIA_ROOT=media_root):
                response = self.client.post(
                    reverse("warranties:create"),
                    {
                        "doc_number": "WRT-SCAN-001",
                        "client": self.client_one.pk,
                        "product": self.product_one.pk,
                        "seller": self.seller_one.pk,
                        "start_date": date.today(),
                        "warranty_months": 12,
                        "end_date": date.today() + timedelta(days=365),
                        "scan_image": uploaded_scan,
                    },
                )
                document = WarrantyDocument.objects.get(
                    doc_number="WRT-SCAN-001"
                )
                self.assertRedirects(response, document.get_absolute_url())
                self.assertTrue(
                    document.scan_image.storage.exists(
                        document.scan_image.name
                    )
                )

    def test_create_form_shows_validation_errors_without_saving(self) -> None:
        response = self.client.post(
            reverse("warranties:create"),
            {
                "doc_number": "WRT-FUTURE",
                "client": self.client_one.pk,
                "product": self.product_one.pk,
                "seller": self.seller_one.pk,
                "start_date": date.today() + timedelta(days=1),
                "warranty_months": 12,
                "end_date": date.today(),
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "не может находиться в будущем")
        self.assertFalse(
            WarrantyDocument.objects.filter(doc_number="WRT-FUTURE").exists()
        )

    def test_update_form_changes_existing_document(self) -> None:
        update_url = reverse(
            "warranties:update",
            args=[self.document_one.slug],
        )
        response = self.client.get(update_url)
        self.assertContains(response, self.document_one.doc_number)

        response = self.client.post(
            update_url,
            {
                "doc_number": self.document_one.doc_number,
                "client": self.client_one.pk,
                "product": self.product_two.pk,
                "seller": self.seller_one.pk,
                "start_date": self.document_one.start_date,
                "warranty_months": 36,
                "end_date": self.document_one.end_date,
            },
        )
        self.document_one.refresh_from_db()
        self.assertRedirects(response, self.document_one.get_absolute_url())
        self.assertEqual(self.document_one.product, self.product_two)
        self.assertEqual(self.document_one.warranty_months, 36)
        self.assertEqual(WarrantyDocument.objects.count(), 2)

    def test_update_missing_document_returns_404(self) -> None:
        response = self.client.get(
            reverse("warranties:update", args=["missing-document"])
        )
        self.assertEqual(response.status_code, 404)

    def test_annul_requires_post_and_keeps_document(self) -> None:
        annul_url = reverse("warranties:annul", args=[self.document_one.slug])
        self.assertEqual(self.client.get(annul_url).status_code, 405)

        response = self.client.post(annul_url)
        self.document_one.refresh_from_db()
        self.assertRedirects(response, self.document_one.get_absolute_url())
        self.assertEqual(
            self.document_one.state,
            WarrantyDocument.State.ANNULLED,
        )
        self.assertTrue(
            WarrantyDocument.objects.filter(pk=self.document_one.pk).exists()
        )

    def test_annul_post_is_protected_by_csrf(self) -> None:
        csrf_client = DjangoTestClient(enforce_csrf_checks=True)
        annul_url = reverse("warranties:annul", args=[self.document_one.slug])

        response = csrf_client.post(annul_url)
        self.assertEqual(response.status_code, 403)

        csrf_client.force_login(self.admin_user)
        csrf_client.get(self.document_one.get_absolute_url())
        token = csrf_client.cookies["csrftoken"].value
        response = csrf_client.post(
            annul_url,
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(response.status_code, 302)

    def test_unknown_warranty_returns_404(self) -> None:
        response = self.client.get(
            reverse("warranties:detail", args=["missing-document"])
        )
        self.assertEqual(response.status_code, 404)

    def test_old_numeric_detail_url_redirects_to_slug(self) -> None:
        response = self.client.get(
            reverse("warranties:detail_by_id", args=[self.document_one.pk])
        )
        self.assertRedirects(response, self.document_one.get_absolute_url())

    def test_client_list_and_reverse_relation(self) -> None:
        response = self.client.get(reverse("clients:list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Петрова Анна Сергеевна")
        self.assertEqual(self.client_one.warranty_documents.count(), 1)

    def test_client_detail_displays_related_warranty(self) -> None:
        response = self.client.get(
            reverse("clients:detail", args=[self.client_one.pk])
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "WRT-2026-001")

    def test_warranty_list_handles_empty_queryset(self) -> None:
        WarrantyDocument.objects.all().delete()
        response = self.client.get(reverse("warranties:list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Документы не найдены")

    def test_multi_field_search(self) -> None:
        response = self.client.get(
            reverse("warranties:search"), {"q": "Lenovo"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "WRT-2026-001")
        self.assertContains(response, "Найдено: 1")

    def test_search_does_not_interpret_query_as_sql(self) -> None:
        response = self.client.get(
            reverse("warranties:search"),
            {"q": "' OR 1=1 --"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Совпадений нет")
        self.assertNotContains(response, "Ноутбук Lenovo IdeaPad 3")

    def test_filter_by_status_and_related_client(self) -> None:
        response = self.client.get(
            reverse("warranties:list"),
            {"status": "active", "client": str(self.client_one.pk)},
        )
        self.assertContains(response, "WRT-2026-001")
        self.assertNotContains(response, "WRT-2026-002")

    def test_custom_queryset_statuses_and_date(self) -> None:
        self.document_one.state = WarrantyDocument.State.ANNULLED
        self.document_one.save(update_fields=["state"])
        self.assertQuerySetEqual(
            WarrantyDocument.objects.annulled(),
            [self.document_one],
        )
        self.assertQuerySetEqual(
            WarrantyDocument.objects.expired(),
            [self.document_two],
        )
        self.assertFalse(WarrantyDocument.objects.active().exists())
        self.assertQuerySetEqual(
            WarrantyDocument.objects.ending_on(self.document_two.end_date),
            [self.document_two],
        )

    def test_invalid_filter_and_sort_values_are_safe(self) -> None:
        response = self.client.get(
            reverse("warranties:list"),
            {"client": "invalid", "sort": "__unsafe"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["sort"], "expiry")
        self.assertEqual(response.context["selected_client"], "")
        self.assertTrue(response.context["filter_form"].is_bound)
        self.assertContains(response, "Выберите корректный вариант")

    def test_pagination_preserves_filter_parameters(self) -> None:
        for number in range(3, 9):
            WarrantyDocument.objects.create(
                doc_number=f"WRT-2026-{number:03d}",
                client=self.client_one,
                product=self.product_one,
                seller=self.seller_one,
                start_date=date.today(),
                warranty_months=12,
                end_date=date.today() + timedelta(days=number),
            )
        response = self.client.get(
            reverse("warranties:list"),
            {"status": "active", "sort": "product"},
        )
        self.assertEqual(response.context["page_obj"].paginator.num_pages, 2)
        self.assertContains(response, "status=active")
        self.assertContains(response, "sort=product")

    def test_statistics_use_annotations_and_aggregates(self) -> None:
        response = self.client.get(reverse("warranties:statistics"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Документы по статусам")
        self.assertContains(response, "Гарантия действует")
        self.assertContains(response, "Средний срок, мес.")

    def test_slug_generated_field_and_absolute_url(self) -> None:
        self.assertEqual(
            self.document_one.slug,
            f"wrt-2026-001-{self.document_one.pk}",
        )
        self.assertTrue(self.document_one.is_extended_warranty)
        self.document_one.warranty_months = 12
        self.document_one.save(update_fields=["warranty_months"])
        self.document_one.refresh_from_db()
        self.assertFalse(self.document_one.is_extended_warranty)
        self.assertEqual(
            self.document_one.get_absolute_url(),
            reverse("warranties:detail", args=[self.document_one.slug]),
        )

    def test_crud_and_protected_relationship(self) -> None:
        document = WarrantyDocument.objects.get(pk=self.document_one.pk)
        document.warranty_months = 36
        document.save(update_fields=["warranty_months"])
        self.assertEqual(
            WarrantyDocument.objects.get(pk=document.pk).warranty_months,
            36,
        )
        with self.assertRaises(ProtectedError):
            self.client_one.delete()
        document.delete()
        self.assertFalse(
            WarrantyDocument.objects.filter(pk=document.pk).exists()
        )

    def test_unknown_client_returns_404(self) -> None:
        response = self.client.get(reverse("clients:detail", args=[999]))
        self.assertEqual(response.status_code, 404)

    @override_settings(DEBUG=False)
    def test_custom_404_page(self) -> None:
        response = self.client.get("/unknown-address/")
        self.assertEqual(response.status_code, 404)
        self.assertContains(response, "Страница не найдена", status_code=404)

    def test_pages_include_accessible_navigation(self) -> None:
        response = self.client.get(reverse("homepage:index"))
        self.assertContains(response, "bootstrap@5.3.3")
        self.assertContains(response, 'href="#main-content"')
        self.assertContains(response, 'aria-label="Основная навигация"')
        self.assertContains(response, "Гарантии (2)")
        self.assertEqual(response.context["site_name"], "Гарантийный реестр")
        self.assertEqual(response.context["registry_documents_count"], 2)

    def test_admin_lists_search_filters_and_inline(self) -> None:
        self.client.force_login(self.admin_user)
        changelist_url = reverse(
            "admin:warranties_warrantydocument_changelist"
        )
        response = self.client.get(changelist_url, {"q": "Lenovo"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "WRT-2026-001")
        self.assertNotContains(response, "WRT-2026-002")

        response = self.client.get(
            changelist_url,
            {"state__exact": WarrantyDocument.State.VALID},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Действителен")

        client_change_url = reverse(
            "admin:clients_client_change",
            args=[self.client_one.pk],
        )
        response = self.client.get(client_change_url)
        self.assertContains(response, "WRT-2026-001")

    def test_admin_bulk_actions_change_state(self) -> None:
        self.client.force_login(self.admin_user)
        changelist_url = reverse(
            "admin:warranties_warrantydocument_changelist"
        )
        response = self.client.post(
            changelist_url,
            {
                "action": "annul_documents",
                "_selected_action": [self.document_one.pk],
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.document_one.refresh_from_db()
        self.assertEqual(
            self.document_one.state,
            WarrantyDocument.State.ANNULLED,
        )
