import uuid

from django.conf import settings
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from conversations.api import InvestigationSerializer
from conversations.models import Conversation
from core.api import error_response
from knowledge_base import rag
from tickets.models import PendingApproval

from . import llm, service


class IssueSerializer(serializers.Serializer):
    message = serializers.CharField(min_length=5, max_length=4000)
    conversation_id = serializers.PrimaryKeyRelatedField(
        queryset=Conversation.objects.all(), required=False, allow_null=True, source="conversation")


class ApprovalSerializer(serializers.ModelSerializer):
    conversation_id = serializers.UUIDField(source="investigation.conversation_id", read_only=True)

    class Meta:
        model = PendingApproval
        fields = ["id", "conversation_id", "reason", "proposed_ticket", "status", "note",
                  "created_at", "decided_at", "completed_at"]


class DecisionSerializer(serializers.Serializer):
    approved = serializers.BooleanField()
    note = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


class RunSerializer(InvestigationSerializer):
    conversation_id = serializers.UUIDField(read_only=True)
    approval_id = serializers.SerializerMethodField()

    class Meta(InvestigationSerializer.Meta):
        fields = InvestigationSerializer.Meta.fields + ["conversation_id", "approval_id"]

    def get_approval_id(self, run) -> str | None:
        approval = PendingApproval.objects.filter(investigation=run).first()
        return str(approval.id) if approval else None


class IssueView(APIView):
    @extend_schema(request=IssueSerializer, responses={201: RunSerializer})
    def post(self, request):
        data = IssueSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        run = service.submit_issue(**data.validated_data)
        return Response(RunSerializer(run).data, status=status.HTTP_201_CREATED)


class ApprovalViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = PendingApproval.objects.select_related("investigation")
    serializer_class = ApprovalSerializer

    def get_queryset(self):
        queryset = super().get_queryset()
        wanted = self.request.query_params.get("status") if self.request else None
        if wanted:
            queryset = queryset.filter(status=wanted)
        conversation = self.request.query_params.get("conversation") if self.request else None
        if conversation:
            try:
                queryset = queryset.filter(investigation__conversation_id=uuid.UUID(conversation))
            except ValueError:
                return queryset.none()
        return queryset

    def _run(self, operation):
        try:
            return Response(RunSerializer(operation()).data)
        except service.ConflictError as exc:
            return error_response("conflict", str(exc), status.HTTP_409_CONFLICT)

    @extend_schema(request=DecisionSerializer, responses=RunSerializer)
    @action(detail=True, methods=["post"])
    def decision(self, request, pk=None):
        approval = self.get_object()
        data = DecisionSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        return self._run(lambda: service.decide(approval, **data.validated_data))

    @extend_schema(request=None, responses=RunSerializer)
    @action(detail=True, methods=["post"])
    def resume(self, request, pk=None):
        approval = self.get_object()
        return self._run(lambda: service.resume(approval))


class AgentStatusView(APIView):
    @extend_schema(responses=inline_serializer("AgentStatus", {
        "ready": serializers.BooleanField(), "llm_provider": serializers.CharField(),
        "llm_model": serializers.CharField(allow_null=True), "indexed_chunks": serializers.IntegerField(),
        "problems": serializers.ListField(child=serializers.CharField())}))
    def get(self, request):
        chunks = rag.chunk_count()
        problems = [p for p in (llm.provider_problem(),
                                None if chunks else "Knowledge base is not indexed.") if p]
        return Response({
            "ready": not problems, "llm_provider": settings.LLM_PROVIDER,
            "llm_model": None if settings.LLM_PROVIDER == "mock" else settings.LLM_MODEL,
            "indexed_chunks": chunks, "problems": problems})
