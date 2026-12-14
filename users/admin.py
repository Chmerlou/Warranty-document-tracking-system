"""Административная панель пользовательской модели."""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from warranties.models import WarrantyDocument

from .models import User


class WarrantyDocumentInline(admin.TabularInline):
    model = WarrantyDocument
    fields = ("doc_number", "client", "product", "end_date", "state")
    extra = 0
    can_delete = False
    show_change_link = True


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = (
        "id",
        "username",
        "name",
        "email",
        "is_staff",
        "is_active",
    )
    list_display_links = ("id", "username")
    search_fields = ("username", "name", "email")
    ordering = ("username",)
    list_per_page = 20
    inlines = (WarrantyDocumentInline,)
    fieldsets = UserAdmin.fieldsets + (
        ("Дополнительная информация", {"fields": ("name",)}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("Дополнительная информация", {"fields": ("name", "email")}),
    )
