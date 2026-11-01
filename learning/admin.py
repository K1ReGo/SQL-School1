from django.contrib import admin
from .models import Task, Submission, TaskAttempt


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "difficulty", "points", "penalty", "order")
    list_filter = ("difficulty",)
    search_fields = ("title",)


@admin.register(Submission)
class SubmissionAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "task", "status", "created_at")
    list_filter = ("status",)


@admin.register(TaskAttempt)
class TaskAttemptAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "task", "solved_at")