"""Общие pytest-фикстуры Django-проекта."""

from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from clients.models import Client
from warranties.models import Product, Seller, WarrantyDocument


@pytest.fixture
def user(db):
    """Создать основного тестового пользователя."""
    return get_user_model().objects.create_user(
        username="test_user",
        email="test_user@example.com",
        password="ReliablePass-2026",
        name="Тестовый пользователь",
    )


@pytest.fixture
def another_user(db):
    """Создать пользователя для проверок разграничения доступа."""
    return get_user_model().objects.create_user(
        username="another_user",
        email="another_user@example.com",
        password="ReliablePass-2026",
        name="Другой пользователь",
    )


@pytest.fixture
def client_record(db):
    return Client.objects.create(name="Тестовый клиент")


@pytest.fixture
def product(db):
    return Product.objects.create(name="Тестовый ноутбук")


@pytest.fixture
def seller(db):
    return Seller.objects.create(name="Тестовый продавец")


@pytest.fixture
def warranty_document(db, user, client_record, product, seller):
    """Создать действующий гарантийный документ пользователя."""
    return WarrantyDocument.objects.create(
        doc_number="TEST-WRT-001",
        owner=user,
        client=client_record,
        product=product,
        seller=seller,
        start_date=timezone.localdate(),
        warranty_months=12,
        end_date=timezone.localdate() + timedelta(days=365),
    )


@pytest.fixture
def another_document(db, another_user, client_record, product, seller):
    """Создать документ другого пользователя для проверок доступа."""
    return WarrantyDocument.objects.create(
        doc_number="TEST-WRT-OTHER",
        owner=another_user,
        client=client_record,
        product=product,
        seller=seller,
        start_date=timezone.localdate(),
        warranty_months=24,
        end_date=timezone.localdate() + timedelta(days=730),
    )


@pytest.fixture
def annulled_document(db, user, client_record, product, seller):
    """Создать аннулированный документ."""
    return WarrantyDocument.objects.create(
        doc_number="TEST-WRT-ANNULLED",
        owner=user,
        client=client_record,
        product=product,
        seller=seller,
        start_date=timezone.localdate(),
        warranty_months=12,
        end_date=timezone.localdate() + timedelta(days=365),
        state=WarrantyDocument.State.ANNULLED,
    )


@pytest.fixture
def expired_document(db, user, client_record, product, seller):
    """Создать истёкший документ."""
    return WarrantyDocument.objects.create(
        doc_number="TEST-WRT-EXPIRED",
        owner=user,
        client=client_record,
        product=product,
        seller=seller,
        start_date=timezone.localdate() - timedelta(days=730),
        warranty_months=12,
        end_date=timezone.localdate() - timedelta(days=365),
    )


@pytest.fixture
def authenticated_client(client, user):
    """Вернуть Django-клиент с авторизованным пользователем."""
    client.force_login(user)
    return client
