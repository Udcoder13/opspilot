from drf_spectacular.utils import extend_schema_view, extend_schema
from rest_framework import serializers, viewsets

from .models import Conversation, InvestigationHistory, Message


class MessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Message
        fields = ["id", "role", "content", "created_at"]


class InvestigationSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvestigationHistory
        fields = ["id", "issue", "category", "severity", "result", "created_at"]


class ConversationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Conversation
        fields = ["id", "title", "created_at", "updated_at"]


class ConversationDetailSerializer(ConversationSerializer):
    messages = MessageSerializer(many=True, read_only=True)
    investigations = InvestigationSerializer(many=True, read_only=True)

    class Meta(ConversationSerializer.Meta):
        fields = ConversationSerializer.Meta.fields + ["messages", "investigations"]


@extend_schema_view(retrieve=extend_schema(responses=ConversationDetailSerializer))
class ConversationViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Conversation.objects.all()

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.action == "retrieve":
            return queryset.prefetch_related("messages", "investigations")
        return queryset

    def get_serializer_class(self):
        return ConversationDetailSerializer if self.action == "retrieve" else ConversationSerializer
