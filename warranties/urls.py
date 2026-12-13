"""Маршруты страниц гарантийных документов."""

from django.urls import path

from . import views

app_name = "warranties"

urlpatterns = [
    path("", views.warranty_list, name="list"),
    path("create/", views.warranty_create, name="create"),
    path("search/", views.warranty_search, name="search"),
    path("statistics/", views.warranty_statistics, name="statistics"),
    path(
        "<int:document_id>/",
        views.warranty_detail_by_id,
        name="detail_by_id",
    ),
    path("<slug:slug>/edit/", views.warranty_update, name="update"),
    path("<slug:slug>/annul/", views.warranty_annul, name="annul"),
    path("<slug:slug>/", views.warranty_detail, name="detail"),
]
