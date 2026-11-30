from django.contrib import admin

from .models import Job


@admin.register(Job)
class JobAdmin(admin.ModelAdmin):
    list_display = ("id", "task", "status", "attempts", "run_after", "finished_at")
    list_filter = ("status", "task")
    readonly_fields = [f.name for f in Job._meta.fields]
    ordering = ("-id",)
