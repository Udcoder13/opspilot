from django.contrib import admin

from .models import Conversation, InvestigationHistory, Message

admin.site.register([Conversation, Message, InvestigationHistory])
