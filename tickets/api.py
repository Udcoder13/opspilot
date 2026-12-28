from rest_framework import serializers, viewsets

from .models import SupportTicket


class TicketSerializer(serializers.ModelSerializer):
    reference = serializers.CharField(read_only=True)

    class Meta:
        model = SupportTicket
        fields = ["id", "reference", "description", "category", "severity", "findings",
                  "status", "created_at", "updated_at"]


class TicketViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = SupportTicket.objects.all()
    serializer_class = TicketSerializer
