"""Shared API behaviour: permission, error format and health check."""
import logging

from django.db import connection
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.views import exception_handler as drf_handler

logger = logging.getLogger(__name__)


def error_response(code: str, message: str, http_status: int, details=None) -> Response:
    return Response({"error": {"code": code, "message": message, "details": details}}, status=http_status)


def exception_handler(exc, context):
    response = drf_handler(exc, context)
    if response is None:
        logger.exception("Unhandled API error")
        return error_response("server_error", "Unexpected server error. See the Django log.",
                              status.HTTP_500_INTERNAL_SERVER_ERROR)
    code = getattr(exc, "default_code", "error")
    detail = response.data.get("detail") if isinstance(response.data, dict) else None
    response.data = {"error": {
        "code": code,
        "message": str(detail or "Request validation failed."),
        "details": None if detail else response.data,
    }}
    return response


class HealthSerializer(serializers.Serializer):
    status = serializers.CharField()
    database = serializers.BooleanField()


class HealthView(APIView):
    @extend_schema(responses=HealthSerializer)
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        return Response({"status": "ok", "database": True})
