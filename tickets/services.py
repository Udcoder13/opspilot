"""All ticket database access."""
from .models import PendingApproval, SupportTicket


def create_ticket(approval_id: str) -> SupportTicket:
    """Create the ticket for an approved request. Idempotent; refuses without approval."""
    approval = PendingApproval.objects.get(pk=approval_id)
    if approval.status != PendingApproval.Status.APPROVED:
        raise PermissionError("Ticket creation requires human approval.")
    ticket, _ = SupportTicket.objects.get_or_create(approval=approval, defaults=approval.proposed_ticket)
    return ticket


def find_ticket(ticket_id: int) -> SupportTicket | None:
    return SupportTicket.objects.filter(pk=ticket_id).first()
