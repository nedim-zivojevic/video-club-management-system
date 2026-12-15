from django.core.exceptions import PermissionDenied


class AdminPermissionMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        url = request.resolver_match
        if url.namespace != "admin" or url.url_name in {"login", "logout"}:
            return None
        if request.user.is_authenticated and not request.user.is_staff:
            raise PermissionDenied

        model_admin = getattr(view_func, "model_admin", None)
        if model_admin and url.url_name.endswith("_changelist") and request.method == "POST":
            if "delete_selected" in request.POST.getlist("action") and not model_admin.has_delete_permission(request):
                raise PermissionDenied
        return None
