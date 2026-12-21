from django.contrib import admin
from .models import AIDecisionLog


@admin.register(AIDecisionLog)
class AIDecisionLogAdmin(admin.ModelAdmin):
    list_display = ('id', 'endpoint', 'model_version', 'accepted', 'created_at')
    list_filter = ('endpoint', 'model_version', 'accepted')
    readonly_fields = ('id', 'user', 'endpoint', 'model_version', 'input_hash', 'output_summary', 'accepted', 'created_at')
