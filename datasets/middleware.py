from django.conf import settings
from django.http import HttpResponse


class ProductionStorageConfigurationMiddleware:
    """
    Prevent production requests from silently using ephemeral local storage.
    This also allows Vercel's build step to import Django settings before the
    Neon and Cloudflare R2 credentials have been added.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not settings.DEBUG:
            missing = []

            if not settings.DATABASE_URL:
                missing.append("Neon PostgreSQL (DATABASE_URL)")

            if not settings.R2_CONFIGURED:
                missing.append("Cloudflare R2 (R2_* variables)")

            if missing:
                message = (
                    "Excel to Diagram production setup is incomplete. "
                    "Configure the following Vercel environment variables: "
                    + ", ".join(missing)
                    + ". See the DEPLOYMENT.md file in the GitHub repository."
                )
                return HttpResponse(
                    message,
                    status=503,
                    content_type="text/plain; charset=utf-8",
                )

        return self.get_response(request)
