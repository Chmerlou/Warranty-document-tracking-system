"""Общие признаки прав пользователя для шаблонов."""


def navigation_context(request):
    """Сообщить навигации, обладает ли пользователь правами менеджера."""
    return {
        "is_manager": request.user.is_authenticated
        and request.user.has_perm("warranties.change_warrantydocument"),
    }
