from django.contrib import admin

from .models import ContentReport


@admin.register(ContentReport)
class ContentReportAdmin(admin.ModelAdmin):
    list_display = ['id', 'reason', 'status', 'issue', 'comment', 'created_at']
    list_filter = ['status', 'reason']
    raw_id_fields = ['issue', 'comment', 'reporter', 'reviewed_by']
