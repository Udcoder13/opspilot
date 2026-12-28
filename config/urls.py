from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter

from agent.views import AgentStatusView, ApprovalViewSet, IssueView
from conversations.api import ConversationViewSet
from core.api import HealthView
from tickets.api import TicketViewSet

router = DefaultRouter()
router.register("conversations", ConversationViewSet)
router.register("tickets", TicketViewSet)
router.register("approvals", ApprovalViewSet)

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/issues/", IssueView.as_view()),
    path("api/health/", HealthView.as_view()),
    path("api/agent/status/", AgentStatusView.as_view()),
    path("api/", include(router.urls)),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema")),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema")),
]
