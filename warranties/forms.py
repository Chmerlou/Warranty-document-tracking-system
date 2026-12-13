"""Формы фильтрации и редактирования гарантийных документов."""

from django import forms
from django.utils import timezone

from clients.models import Client

from .models import Product, Seller, WarrantyDocument


class WarrantyFilterForm(forms.Form):
    """Проверить GET-параметры реестра до применения к QuerySet."""

    STATUS_CHOICES = (
        ("", "Все статусы"),
        ("active", "Действующие"),
        ("expired", "Истёкшие"),
        ("today", "Заканчиваются сегодня"),
        ("annulled", "Аннулированные"),
    )
    SORT_CHOICES = (
        ("expiry", "Сначала ближайшие"),
        ("expiry_desc", "Сначала дальние"),
        ("product", "По товару"),
        ("client", "По клиенту"),
    )

    q = forms.CharField(
        required=False,
        max_length=200,
        label="Номер или название",
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "type": "search",
                "placeholder": "Документ, товар, клиент или продавец",
            }
        ),
    )
    status = forms.ChoiceField(
        required=False,
        label="Статус",
        choices=STATUS_CHOICES,
        widget=forms.Select(attrs={"class": "form-control"}),
    )
    client = forms.ModelChoiceField(
        required=False,
        label="Клиент",
        queryset=Client.objects.order_by("name", "pk"),
        empty_label="Все клиенты",
        widget=forms.Select(attrs={"class": "form-control"}),
    )
    sort = forms.ChoiceField(
        required=False,
        label="Сортировка",
        choices=SORT_CHOICES,
        initial="expiry",
        widget=forms.Select(attrs={"class": "form-control"}),
    )


class WarrantyDocumentForm(forms.ModelForm):
    """Создавать и изменять разрешённые поля гарантийного документа."""

    class Meta:
        model = WarrantyDocument
        fields = (
            "doc_number",
            "client",
            "product",
            "seller",
            "start_date",
            "warranty_months",
            "end_date",
            "scan_image",
        )
        labels = {
            "doc_number": "Номер документа",
            "client": "Клиент",
            "product": "Товар",
            "seller": "Продавец",
            "start_date": "Дата начала гарантии",
            "warranty_months": "Срок гарантии в месяцах",
            "end_date": "Дата окончания гарантии",
            "scan_image": "Скан гарантийного документа",
        }
        help_texts = {
            "doc_number": (
                "Например: WRT-2026-003. Номер должен быть уникальным."
            ),
            "start_date": "Дата начала не может находиться в будущем.",
            "end_date": "Дата окончания должна быть позже даты начала.",
            "scan_image": (
                "Необязательное изображение PNG, JPEG или WebP до 5 МБ."
            ),
        }
        widgets = {
            "doc_number": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "WRT-2026-003"}
            ),
            "client": forms.Select(attrs={"class": "form-control"}),
            "product": forms.Select(attrs={"class": "form-control"}),
            "seller": forms.Select(attrs={"class": "form-control"}),
            "start_date": forms.DateInput(
                attrs={"class": "form-control", "type": "date"}
            ),
            "warranty_months": forms.NumberInput(
                attrs={"class": "form-control", "min": 1}
            ),
            "end_date": forms.DateInput(
                attrs={"class": "form-control", "type": "date"}
            ),
            "scan_image": forms.ClearableFileInput(
                attrs={
                    "class": "form-control",
                    "accept": "image/png,image/jpeg,image/webp",
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["client"].queryset = Client.objects.order_by("name", "pk")
        self.fields["product"].queryset = Product.objects.order_by(
            "name", "pk"
        )
        self.fields["seller"].queryset = Seller.objects.order_by("name", "pk")

    def clean_doc_number(self):
        """Нормализовать номер до проверки уникальности ModelForm."""
        return self.cleaned_data["doc_number"].strip().upper()

    def clean_start_date(self):
        """Запретить регистрацию гарантии с будущей датой начала."""
        start_date = self.cleaned_data["start_date"]
        if start_date > timezone.localdate():
            raise forms.ValidationError(
                "Дата начала гарантии не может находиться в будущем."
            )
        return start_date

    def clean_scan_image(self):
        """Ограничить размер и разрешённые форматы загружаемого скана."""
        image = self.cleaned_data.get("scan_image")
        if not image:
            return image
        if image.size > 5 * 1024 * 1024:
            raise forms.ValidationError(
                "Размер изображения не должен превышать 5 МБ."
            )
        content_type = getattr(image, "content_type", "")
        allowed_types = {"image/png", "image/jpeg", "image/webp"}
        if content_type and content_type not in allowed_types:
            raise forms.ValidationError(
                "Загрузите изображение в формате PNG, JPEG или WebP."
            )
        return image

    def clean(self):
        """Проверить взаимное расположение дат гарантии."""
        cleaned_data = super().clean()
        start_date = cleaned_data.get("start_date")
        end_date = cleaned_data.get("end_date")
        if start_date and end_date and end_date <= start_date:
            raise forms.ValidationError(
                "Дата окончания гарантии должна быть позже даты начала."
            )
        return cleaned_data
