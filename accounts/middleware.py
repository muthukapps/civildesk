from .models import Organization


def get_subdomain_org(request):
    """
    Extract org from a nested subdomain, e.g.
    vigneshconstruction.cd.velq.in -> org with slug 'vigneshconstruction'.
    'cd' is CivilDesk's short product code. The bare cd.velq.in (3 labels)
    is the superadmin root, no org.
    """
    host = request.get_host().split(':')[0]  # strip port if present
    parts = host.split('.')
    # Expect <org>.cd.velq.in -> 4 labels, first one is the org slug
    if len(parts) >= 4 and parts[1] == 'cd':
        try:
            return Organization.objects.get(slug=parts[0], is_active=True)
        except Organization.DoesNotExist:
            pass
    return None


class OrganizationMiddleware:
    """
    Attaches request.org, request.org_role, request.is_org_admin from the
    logged-in user's membership (this is the security boundary — access is
    governed by membership, not by which subdomain was typed).

    Also attaches request.subdomain_org, detected from a nested subdomain
    (<org>.cd.velq.in). Not yet used to restrict login or branding —
    that's a future step once a custom login view is built, same as
    policymanager's CustomLoginView cross-checks subdomain against
    membership. For now it's available for that later use.
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.org = None
        request.org_role = None
        request.is_org_admin = False
        request.subdomain_org = get_subdomain_org(request)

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
