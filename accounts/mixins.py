from django.contrib import messages
from django.shortcuts import redirect


class OrgAdminMixin:
    """
    Blocks access to a view unless the user is owner/admin/superuser.
    """
    def dispatch(self, request, *args, **kwargs):
        if not request.is_org_admin:
            messages.error(request, "You don't have permission to access this page.")
            return redirect('dashboard')
        return super().dispatch(request, *args, **kwargs)
