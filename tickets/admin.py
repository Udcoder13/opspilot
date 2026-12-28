from django.contrib import admin

from .models import PendingApproval, SupportTicket


@admin.register(SupportTicket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ["reference", "category", "severity", "status", "created_at"]
    list_filter = ["status", "severity"]


@admin.register(PendingApproval)
class ApprovalAdmin(admin.ModelAdmin):
    """Read-only: decisions must go through the API so the workflow resumes."""

    list_display = ["id", "status", "created_at"]

    def has_change_permission(self, request, obj=None) -> bool:
        return False
