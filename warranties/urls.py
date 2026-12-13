"""Маршруты страниц гарантийных документов."""

from django.urls import path

from . import views

app_name = "warranties"

urlpatterns = [
    path("", views.WarrantyListView.as_view(), name="list"),
    path("create/", views.WarrantyCreateView.as_view(), name="create"),
    path("search/", views.warranty_search, name="search"),
    path("statistics/", views.warranty_statistics, name="statistics"),
    path(
        "<int:document_id>/",
        views.warranty_detail_by_id,
        name="detail_by_id",
    ),
    path(
        "<slug:slug>/edit/",
        views.WarrantyUpdateView.as_view(),
        name="update",
    ),
    path("<slug:slug>/annul/", views.warranty_annul, name="annul"),
    path("<slug:slug>/", views.WarrantyDetailView.as_view(), name="detail"),
]
