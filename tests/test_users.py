"""Тесты пользовательской подсистемы и разграничения доступа ПР14."""

from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.test import TestCase, override_settings
from django.urls import reverse

from clients.models import Client
from warranties.models import Product, Seller, WarrantyDocument


class UserAccountTests(TestCase):
    password = "ReliablePass-2026"

    def test_registration_hashes_password_and_opens_confirmation(self):
        response = self.client.post(
            reverse("users:register"),
            {
                "username": "new-user",
                "name": "Новый пользователь",
                "email": "new@example.com",
                "password1": self.password,
                "password2": self.password,
            },
        )

        self.assertRedirects(response, reverse("users:register_done"))
        user = get_user_model().objects.get(username="new-user")
        self.assertTrue(user.check_password(self.password))
        self.assertNotEqual(user.password, self.password)

        response = self.client.post(
            reverse("users:register"),
            {
                "username": "another-user",
                "name": "Другой пользователь",
                "email": "NEW@example.com",
                "password1": self.password,
                "password2": self.password,
            },
        )
        self.assertContains(response, "электронной почтой уже существует")
        self.assertFalse(
            get_user_model().objects.filter(username="another-user").exists()
        )

    def test_login_and_post_logout_manage_session(self):
        user = get_user_model().objects.create_user(
            username="session-user",
            name="Пользователь",
            email="session@example.com",
            password=self.password,
        )

        response = self.client.post(
            reverse("users:login"),
            {"username": user.username, "password": self.password},
        )
        self.assertRedirects(response, reverse("homepage:index"))
        self.assertIn("_auth_user_id", self.client.session)

        response = self.client.post(reverse("users:logout"))
        self.assertRedirects(response, reverse("homepage:index"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_profile_requires_login_and_does_not_expose_username(self):
        user = get_user_model().objects.create_user(
            username="profile-user",
            name="Старое имя",
            email="old@example.com",
            password=self.password,
        )
        profile_url = reverse("users:profile")
        response = self.client.get(profile_url)
        self.assertRedirects(
            response,
            f"{reverse('users:login')}?next={profile_url}",
        )

        self.client.force_login(user)
        response = self.client.get(profile_url)
        self.assertNotIn("username", response.context["form"].fields)
        response = self.client.post(
            profile_url,
            {"name": "Новое имя", "email": "new@example.com"},
        )
        self.assertRedirects(response, profile_url)
        user.refresh_from_db()
        self.assertEqual(user.name, "Новое имя")
        self.assertEqual(user.username, "profile-user")

    def test_password_change_uses_django_auth_view(self):
        user = get_user_model().objects.create_user(
            username="password-user",
            name="Пользователь",
            email="password@example.com",
            password=self.password,
        )
        self.client.force_login(user)
        response = self.client.post(
            reverse("users:password_change"),
            {
                "old_password": self.password,
                "new_password1": "UpdatedPass-2026",
                "new_password2": "UpdatedPass-2026",
            },
        )
        self.assertRedirects(response, reverse("users:password_change_done"))
        user.refresh_from_db()
        self.assertTrue(user.check_password("UpdatedPass-2026"))

    def test_password_reset_writes_email_to_file_backend(self):
        get_user_model().objects.create_user(
            username="reset-user",
            name="Пользователь",
            email="reset@example.com",
            password=self.password,
        )
        with TemporaryDirectory() as email_directory:
            with override_settings(
                EMAIL_BACKEND=(
                    "django.core.mail.backends.filebased.EmailBackend"
                ),
                EMAIL_FILE_PATH=Path(email_directory),
            ):
                response = self.client.post(
                    reverse("users:password_reset"),
                    {"email": "reset@example.com"},
                )

            self.assertRedirects(
                response,
                reverse("users:password_reset_done"),
            )
            messages = list(Path(email_directory).iterdir())
            self.assertEqual(len(messages), 1)
            self.assertIn(
                "/users/password-reset/",
                messages[0].read_text(),
            )


class WarrantyAccessTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user_model = get_user_model()
        cls.user_a = user_model.objects.create_user(
            username="owner-a",
            name="Владелец А",
            email="a@example.com",
            password="ReliablePass-2026",
        )
        cls.user_b = user_model.objects.create_user(
            username="owner-b",
            name="Владелец Б",
            email="b@example.com",
            password="ReliablePass-2026",
        )
        cls.client_record = Client.objects.create(name="Тестовый клиент")
        cls.product = Product.objects.create(name="Тестовый товар")
        cls.seller = Seller.objects.create(name="Тестовый продавец")
        cls.document_a = cls.create_document("OWNER-A", cls.user_a, 100)
        cls.document_b = cls.create_document("OWNER-B", cls.user_b, 200)

    @classmethod
    def create_document(cls, number, owner, days):
        return WarrantyDocument.objects.create(
            doc_number=number,
            client=cls.client_record,
            product=cls.product,
            seller=cls.seller,
            owner=owner,
            start_date=date.today(),
            warranty_months=12,
            end_date=date.today() + timedelta(days=days),
        )

    def test_anonymous_user_is_redirected_from_document_operations(self):
        protected_urls = (
            reverse("warranties:list"),
            self.document_a.get_absolute_url(),
            reverse("warranties:create"),
            reverse("warranties:update", args=[self.document_a.slug]),
            reverse("warranties:search"),
        )
        for url in protected_urls:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 302)
                self.assertTrue(
                    response.url.startswith(reverse("users:login"))
                )

    def test_owner_sees_and_changes_only_own_documents(self):
        self.client.force_login(self.user_a)
        response = self.client.get(reverse("warranties:list"))
        self.assertContains(response, self.document_a.doc_number)
        self.assertNotContains(response, self.document_b.doc_number)
        self.assertEqual(
            self.client.get(self.document_b.get_absolute_url()).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(
                reverse("warranties:update", args=[self.document_b.slug])
            ).status_code,
            404,
        )
        response = self.client.post(
            reverse("warranties:annul", args=[self.document_b.slug])
        )
        self.assertEqual(response.status_code, 404)
        self.document_b.refresh_from_db()
        self.assertEqual(self.document_b.state, WarrantyDocument.State.VALID)

    def test_create_assigns_current_user_on_server(self):
        self.client.force_login(self.user_a)
        response = self.client.post(
            reverse("warranties:create"),
            {
                "doc_number": "OWNER-NEW",
                "client": self.client_record.pk,
                "product": self.product.pk,
                "seller": self.seller.pk,
                "start_date": date.today(),
                "warranty_months": 12,
                "end_date": date.today() + timedelta(days=365),
                "owner": self.user_b.pk,
            },
        )
        document = WarrantyDocument.objects.get(doc_number="OWNER-NEW")
        self.assertRedirects(response, document.get_absolute_url())
        self.assertEqual(document.owner, self.user_a)

    def test_manager_group_grants_cross_owner_access_and_badge(self):
        group = Group.objects.create(name="Менеджеры гарантий")
        permissions = Permission.objects.filter(
            codename__in=(
                "view_warrantydocument",
                "change_warrantydocument",
                "annul_any_warrantydocument",
            )
        )
        group.permissions.set(permissions)
        self.user_a.groups.add(group)
        self.client.force_login(self.user_a)

        response = self.client.get(reverse("warranties:list"))
        self.assertContains(response, self.document_b.doc_number)
        self.assertContains(response, "Менеджер")
        self.assertEqual(
            self.client.get(self.document_b.get_absolute_url()).status_code,
            200,
        )
        response = self.client.post(
            reverse("warranties:annul", args=[self.document_b.slug])
        )
        self.assertEqual(response.status_code, 302)
        self.document_b.refresh_from_db()
        self.assertEqual(
            self.document_b.state,
            WarrantyDocument.State.ANNULLED,
        )
