"""Страницы гарантийных документов на основе Django ORM."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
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
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from clients.models import Client
from warranty_tracker.utils import DataMixin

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


def documents_available_to(user):
    """Вернуть документы пользователя либо все документы для менеджера."""
    documents = WarrantyDocument.objects.all()
    if user.has_perm("warranties.change_warrantydocument"):
        return documents
    return documents.filter(owner=user)


class WarrantyListView(LoginRequiredMixin, DataMixin, ListView):
    """Показать документы с фильтрами и встроенной пагинацией ListView."""

    model = WarrantyDocument
    template_name = "warranties/warranty_list.html"
    context_object_name = "documents"
    title_page = "Гарантийные документы"
    extra_context = {
        "page_description": (
            "Реестр товаров, клиентов, продавцов и сроков гарантии."
        )
    }
    allow_empty = True

    def get_queryset(self):
        today = timezone.localdate()
        self.filter_form = WarrantyFilterForm(self.request.GET or None)
        self.query = ""
        self.status = ""
        self.client = None
        self.sort = "expiry"
        if self.filter_form.is_bound and self.filter_form.is_valid():
            self.query = self.filter_form.cleaned_data.get("q", "").strip()
            self.status = self.filter_form.cleaned_data.get("status", "")
            self.client = self.filter_form.cleaned_data.get("client")
            self.sort = self.filter_form.cleaned_data.get("sort") or "expiry"

        documents = documents_available_to(self.request.user)
        if self.query:
            documents = documents.filter(
                Q(doc_number__icontains=self.query)
                | Q(client__name__icontains=self.query)
                | Q(product__name__icontains=self.query)
                | Q(seller__name__icontains=self.query)
            )
        if self.status == "active":
            documents = documents.active()
        elif self.status == "expired":
            documents = documents.expired()
        elif self.status == "today":
            documents = documents.active().ending_on(today)
        elif self.status == "annulled":
            documents = documents.annulled()
        else:
            self.status = ""
        if self.client is not None:
            documents = documents.filter(client=self.client)

        sort_fields = {
            "expiry": ("end_date", "doc_number"),
            "expiry_desc": ("-end_date", "doc_number"),
            "product": ("product__name", "doc_number"),
            "client": ("client__name", "doc_number"),
        }
        if self.sort not in sort_fields:
            self.sort = "expiry"

        return (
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
            .order_by(*sort_fields[self.sort])
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "document_count": context["paginator"].count,
                "filter_form": self.filter_form,
                "query": self.query,
                "selected_status": self.status,
                "selected_client": (
                    str(self.client.pk) if self.client else ""
                ),
                "sort": self.sort,
            }
        )
        return context


class WarrantyDetailView(LoginRequiredMixin, DataMixin, DetailView):
    """Показать один документ, заранее загрузив связанные объекты."""

    model = WarrantyDocument
    template_name = "warranties/warranty_detail.html"
    context_object_name = "document"
    slug_field = "slug"
    slug_url_kwarg = "slug"

    def get_queryset(self):
        return documents_available_to(self.request.user).select_related(
            "client",
            "product",
            "seller",
            "owner",
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        return self.get_mixin_context(
            context,
            title=f"Документ {self.object.doc_number}",
        )


@login_required
def warranty_detail_by_id(
    request: HttpRequest,
    document_id: int,
) -> HttpResponse:
    """Сохранить старые числовые адреса и перенаправить на slug."""
    document = get_object_or_404(
        documents_available_to(request.user),
        pk=document_id,
    )
    return redirect(document.get_absolute_url())


class WarrantyCreateView(LoginRequiredMixin, DataMixin, CreateView):
    """Создать гарантийный документ средствами CreateView."""

    model = WarrantyDocument
    form_class = WarrantyDocumentForm
    template_name = "warranties/warranty_form.html"
    context_object_name = "document"
    title_page = "Новый гарантийный документ"

    def get_initial(self):
        initial = super().get_initial()
        initial["start_date"] = timezone.localdate()
        return initial

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        return self.get_mixin_context(
            context,
            is_editing=False,
            submit_label="Создать документ",
        )

    def form_valid(self, form):
        form.instance.owner = self.request.user
        response = super().form_valid(form)
        messages.success(self.request, "Гарантийный документ создан.")
        return response


class WarrantyUpdateView(LoginRequiredMixin, DataMixin, UpdateView):
    """Изменить гарантийный документ средствами UpdateView."""

    model = WarrantyDocument
    form_class = WarrantyDocumentForm
    template_name = "warranties/warranty_form.html"
    context_object_name = "document"
    slug_field = "slug"
    slug_url_kwarg = "slug"
    title_page = "Редактирование гарантийного документа"

    def get_queryset(self):
        return documents_available_to(self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        return self.get_mixin_context(
            context,
            is_editing=True,
            submit_label="Сохранить изменения",
        )

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(
            self.request,
            "Изменения гарантийного документа сохранены.",
        )
        return response


@login_required
@require_POST
def warranty_annul(
    request: HttpRequest,
    slug: str,
) -> HttpResponse:
    """Аннулировать действующий документ, сохранив запись в истории."""
    documents = WarrantyDocument.objects.exclude(
        state=WarrantyDocument.State.ANNULLED
    )
    if not request.user.has_perm(
        "warranties.annul_any_warrantydocument"
    ):
        documents = documents.filter(owner=request.user)
    document = get_object_or_404(
        documents,
        slug=slug,
    )
    document.state = WarrantyDocument.State.ANNULLED
    document.save(update_fields=["state"])
    messages.success(request, "Гарантийный документ аннулирован.")
    return redirect(document)


@login_required
def warranty_search(request: HttpRequest) -> HttpResponse:
    """Найти документы по номеру и нескольким связанным полям."""
    query = request.GET.get("q", "").strip()
    documents = WarrantyDocument.objects.none()
    if query:
        documents = (
            documents_available_to(request.user).select_related(
                "client",
                "product",
                "seller",
                "owner",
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
