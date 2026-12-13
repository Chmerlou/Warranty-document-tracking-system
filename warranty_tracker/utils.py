"""Общие примеси классовых представлений проекта."""


class DataMixin:
    """Добавить единые заголовки, пагинацию и данные контекста."""

    title_page = None
    paginate_by = 5

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if self.title_page:
            context["title"] = self.title_page
        return context

    def get_mixin_context(self, context, **kwargs):
        """Дополнить уже сформированный контекст представления."""
        if self.title_page:
            context["title"] = self.title_page
        context.update(kwargs)
        return context
