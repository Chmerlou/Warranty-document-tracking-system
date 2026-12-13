"""Страницы гарантийных документов на основе Django ORM."""

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import (
    Avg,
    Case,
    CharField,
    Count,
    F,
    Max,
    Min,
    Q,
    Value,
    When,
)
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from clients.models import Client

from .forms import WarrantyDocumentForm, WarrantyFilterForm
from .models import WarrantyDocument


def _status_expression(today):
    """Вернуть вычисляемый ORM-статус гарантии для списка и статистики."""
    return Case(
        When(
            state=WarrantyDocument.State.ANNULLED,
            then=Value("Документ аннулирован"),
        ),
        When(end_date__lt=today, then=Value("Гарантия истекла")),
        When(end_date=today, then=Value("Последний день гарантии")),
        default=Value("Гарантия действует"),
        output_field=CharField(),
    )


def warranty_list(request: HttpRequest) -> HttpResponse:
    """Показать документы с поиском, фильтрами, сортировкой и страницами."""
    today = timezone.localdate()
    form = WarrantyFilterForm(request.GET or None)
    query = ""
    status = ""
    client = None
    sort = "expiry"
    if form.is_bound and form.is_valid():
        query = form.cleaned_data.get("q", "").strip()
        status = form.cleaned_data.get("status", "")
        client = form.cleaned_data.get("client")
        sort = form.cleaned_data.get("sort") or "expiry"

    documents = WarrantyDocument.objects.all()
    if query:
        documents = documents.filter(
            Q(doc_number__icontains=query)
            | Q(client__name__icontains=query)
            | Q(product__name__icontains=query)
            | Q(seller__name__icontains=query)
        )
    if status == "active":
        documents = documents.active()
    elif status == "expired":
        documents = documents.expired()
    elif status == "today":
        documents = documents.active().ending_on(today)
    elif status == "annulled":
        documents = documents.annulled()
    else:
        status = ""
    if client is not None:
        documents = documents.filter(client=client)

    sort_fields = {
        "expiry": ("end_date", "doc_number"),
        "expiry_desc": ("-end_date", "doc_number"),
        "product": ("product__name", "doc_number"),
        "client": ("client__name", "doc_number"),
    }
    if sort not in sort_fields:
        sort = "expiry"

    documents = (
        documents.annotate(
            product_name=F("product__name"),
            client_name=F("client__name"),
            seller_name=F("seller__name"),
            status=_status_expression(today),
        )
        .values(
            "id",
            "slug",
            "doc_number",
            "client_id",
            "product_name",
            "client_name",
            "seller_name",
            "start_date",
            "warranty_months",
            "end_date",
            "status",
            "state",
            "is_extended_warranty",
        )
        .order_by(*sort_fields[sort])
    )
    paginator = Paginator(documents, 5)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "warranties/warranty_list.html",
        {
            "documents": page_obj,
            "page_obj": page_obj,
            "document_count": paginator.count,
            "filter_form": form,
            "query": query,
            "selected_status": status,
            "selected_client": str(client.pk) if client else "",
            "sort": sort,
        },
    )


def warranty_detail(
    request: HttpRequest,
    slug: str,
) -> HttpResponse:
    """Показать документ и связанные объекты либо вернуть 404."""
    document = get_object_or_404(
        WarrantyDocument.objects.select_related(
            "client",
            "product",
            "seller",
        ),
        slug=slug,
    )
    return render(
        request,
        "warranties/warranty_detail.html",
        {"document": document},
    )


def warranty_detail_by_id(
    request: HttpRequest,
    document_id: int,
) -> HttpResponse:
    """Сохранить старые числовые адреса и перенаправить на slug."""
    document = get_object_or_404(WarrantyDocument, pk=document_id)
    return redirect(document.get_absolute_url())


def warranty_create(request: HttpRequest) -> HttpResponse:
    """Создать гарантийный документ после проверки ModelForm."""
    if request.method == "POST":
        form = WarrantyDocumentForm(request.POST, request.FILES)
        if form.is_valid():
            document = form.save()
            messages.success(request, "Гарантийный документ создан.")
            return redirect(document)
    else:
        form = WarrantyDocumentForm(
            initial={"start_date": timezone.localdate()}
        )

    return render(
        request,
        "warranties/warranty_form.html",
        {
            "form": form,
            "is_editing": False,
            "page_title": "Новый гарантийный документ",
            "submit_label": "Создать документ",
        },
    )


def warranty_update(
    request: HttpRequest,
    slug: str,
) -> HttpResponse:
    """Изменить существующий документ через ModelForm и instance."""
    document = get_object_or_404(WarrantyDocument, slug=slug)
    if request.method == "POST":
        form = WarrantyDocumentForm(
            request.POST,
            request.FILES,
            instance=document,
        )
        if form.is_valid():
            document = form.save()
            messages.success(
                request,
                "Изменения гарантийного документа сохранены.",
            )
            return redirect(document)
    else:
        form = WarrantyDocumentForm(instance=document)

    return render(
        request,
        "warranties/warranty_form.html",
        {
            "document": document,
            "form": form,
            "is_editing": True,
            "page_title": f"Редактирование {document.doc_number}",
            "submit_label": "Сохранить изменения",
        },
    )


@require_POST
def warranty_annul(
    request: HttpRequest,
    slug: str,
) -> HttpResponse:
    """Аннулировать действующий документ, сохранив запись в истории."""
    document = get_object_or_404(
        WarrantyDocument.objects.exclude(
            state=WarrantyDocument.State.ANNULLED
        ),
        slug=slug,
    )
    document.state = WarrantyDocument.State.ANNULLED
    document.save(update_fields=["state"])
    messages.success(request, "Гарантийный документ аннулирован.")
    return redirect(document)


def warranty_search(request: HttpRequest) -> HttpResponse:
    """Найти документы по номеру и нескольким связанным полям."""
    query = request.GET.get("q", "").strip()
    documents = WarrantyDocument.objects.none()
    if query:
        documents = (
            WarrantyDocument.objects.select_related(
                "client",
                "product",
                "seller",
            )
            .filter(
                Q(doc_number__icontains=query)
                | Q(client__name__icontains=query)
                | Q(product__name__icontains=query)
                | Q(seller__name__icontains=query)
            )
            .order_by("end_date", "doc_number")
        )

    return render(
        request,
        "warranties/warranty_search.html",
        {
            "documents": documents,
            "query": query,
            "searched": bool(query),
        },
    )


def warranty_statistics(request: HttpRequest) -> HttpResponse:
    """Показать группировки и агрегаты, рассчитанные через ORM."""
    today = timezone.localdate()
    status_statistics = (
        WarrantyDocument.objects.annotate(status=_status_expression(today))
        .values("status")
        .annotate(documents_count=Count("id"))
        .order_by("-documents_count", "status")
    )
    client_statistics = (
        Client.objects.annotate(
            documents_count=Count("warranty_documents"),
            active_count=Count(
                "warranty_documents",
                filter=Q(
                    warranty_documents__state=(
                        WarrantyDocument.State.VALID
                    ),
                    warranty_documents__end_date__gte=today,
                ),
            ),
            client_name=F("name"),
        )
        .values("id", "client_name", "documents_count", "active_count")
        .order_by("-documents_count", "client_name")
    )
    repeat_clients = (
        Client.objects.annotate(
            documents_count=Count("warranty_documents"),
            client_name=F("name"),
        )
        .filter(documents_count__gt=1)
        .values("client_name", "documents_count")
        .order_by("-documents_count", "client_name")
    )
    warranty_summary = WarrantyDocument.objects.aggregate(
        average_months=Avg("warranty_months"),
        earliest_end_date=Min("end_date"),
        latest_end_date=Max("end_date"),
    )

    return render(
        request,
        "warranties/statistics.html",
        {
            "status_statistics": status_statistics,
            "client_statistics": client_statistics,
            "repeat_clients": repeat_clients,
            "warranty_summary": warranty_summary,
        },
    )
