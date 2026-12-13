"""Представления главной страницы и общих ошибок сайта."""

from django.db.models import Count, Q
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.generic import TemplateView

from warranties.models import WarrantyDocument


class HomePageView(TemplateView):
    """Показать главную страницу через TemplateView, сохранив ORM-сводку."""

    template_name = "homepage/index.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            WarrantyDocument.objects.aggregate(
                document_count=Count("id"),
                active_count=Count(
                    "id",
                    filter=Q(
                        state=WarrantyDocument.State.VALID,
                        end_date__gte=timezone.localdate(),
                    ),
                ),
                client_count=Count("client_id", distinct=True),
            )
        )
        return context


def page_not_found(
    request: HttpRequest,
    exception: Exception,
) -> HttpResponse:
    """Показать оформленную страницу для неизвестного адреса."""
    return render(request, "404.html", status=404)
