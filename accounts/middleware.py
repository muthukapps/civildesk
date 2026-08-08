class OrganizationMiddleware:
    """
    Attaches request.org, request.org_role, request.is_org_admin from the
    logged-in user's membership. Superusers with a membership get org
    context too; superusers without one are org-less (request.org = None).
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.org = None
        request.org_role = None
        request.is_org_admin = False

        if request.user.is_authenticated:
            if request.user.is_superuser:
                request.is_org_admin = True
            try:
                membership = request.user.membership
                if membership.is_active and membership.organization.is_active:
                    request.org = membership.organization
                    request.org_role = membership.role
                    if membership.role in ('owner', 'admin'):
                        request.is_org_admin = True
            except Exception:
                pass

        return self.get_response(request)
