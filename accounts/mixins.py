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


class OrgRequiredMixin:
    """
    Blocks access to a view unless request.org is set. Superusers without
    an OrganizationMembership are legitimately org-less (see
    OrganizationMiddleware) — without this guard, any view that assigns
    request.org straight into a new org-scoped model hits a NOT NULL
    constraint instead of a friendly message.
    """
    def dispatch(self, request, *args, **kwargs):
        if request.org is None:
            messages.error(request, "Your account isn't linked to an organization — contact an admin.")
            return redirect('dashboard')
        return super().dispatch(request, *args, **kwargs)
