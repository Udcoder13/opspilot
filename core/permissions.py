import secrets

from django.conf import settings
from rest_framework import permissions


class LocalTokenPermission(permissions.BasePermission):
    """Open for local demos; requires X-API-Token if OPSPILOT_API_TOKEN is set."""

    def has_permission(self, request, view) -> bool:
        if not settings.API_TOKEN:
            return True
        supplied = request.headers.get("X-API-Token", "")
        return secrets.compare_digest(supplied.encode(), settings.API_TOKEN.encode())
