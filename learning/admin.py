from django import forms
from django.contrib import admin
from django.core.exceptions import ValidationError
from django.utils.html import format_html, format_html_join

from .models import Task, Submission, TaskAttempt, HintPurchase
from .services import execute_readonly_query, serialize_result, SQLExecutionError


class TaskAdminForm(forms.ModelForm):
    class Meta:
        model = Task
        fields = "__all__"

    def clean_reference_sql(self):
        sql = (self.cleaned_data.get("reference_sql") or "").strip()
        if not sql:
            raise ValidationError("Введите эталонный SELECT-запрос.")

        try:
            rows, columns = execute_readonly_query(sql)
        except SQLExecutionError as error:
            raise ValidationError(f"Эталонный запрос не выполнен: {error}") from error

        # Сохраняем фактический вывод эталонного SQL при валидации формы.
        self.expected_result_data = serialize_result(rows, columns)
        return sql


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    form = TaskAdminForm
    list_display = ("id", "title", "difficulty", "points", "penalty", "order")
    list_filter = ("difficulty",)
    search_fields = ("title", "description", "reference_sql")
    readonly_fields = ("expected_result_preview",)

    fieldsets = (
        ("Основная информация", {
            "fields": ("title", "description", "difficulty", "order")
        }),
        ("Награды", {
            "fields": ("points", "penalty")
        }),
        ("SQL-задание", {
            "fields": ("reference_sql", "expected_result_preview", "hint")
        }),
    )

    def save_model(self, request, obj, form, change):
        expected_result = getattr(form, "expected_result_data", None)

        # Если эталонный SQL не менялся и поле не проходило повторную
        # валидацию в конкретной форме — пересчитываем его перед сохранением.
        if expected_result is None:
            try:
                rows, columns = execute_readonly_query(obj.reference_sql)
                expected_result = serialize_result(rows, columns)
            except SQLExecutionError as error:
                raise ValidationError(
                    f"Не удалось сохранить задачу: {error}"
                ) from error

        obj.expected_result = expected_result
        super().save_model(request, obj, form, change)

    @admin.display(description="Ожидаемый результат эталонного SQL")
    def expected_result_preview(self, obj):
        if not obj or not obj.expected_result:
            return format_html(
                '<div style="padding:12px;background:#f5f1e6;border-left:3px solid #b99a58;">'
                'После первого сохранения здесь появится результат выполнения эталонного SQL.'
                '</div>'
            )

        data = obj.expected_result
        columns = data.get("columns", [])
        rows = data.get("rows", [])

        if not columns:
            return "Эталонный запрос пока не возвращает таблицу."

        header = format_html_join(
            "",
            "<th style='padding:8px 12px;background:#344033;color:white'>{}</th>",
            ((column,) for column in columns),
        )
        body = format_html_join(
            "",
            "<tr>{}</tr>",
            (
                (
                    format_html_join(
                        "",
                        "<td style='padding:8px 12px;border:1px solid #ddd'>{}</td>",
                        ((("NULL" if value is None else str(value)),) for value in row),
                    ),
                )
                for row in rows
            ),
        )

        if not rows:
            body = format_html(
                "<tr><td colspan='{}' style='padding:10px'>Запрос выполнен: 0 строк.</td></tr>",
                len(columns),
            )

        return format_html(
            "<div style='overflow-x:auto'><p><b>Строк: {}</b></p>"
            "<table style='border-collapse:collapse;width:100%'><thead><tr>{}</tr></thead>"
            "<tbody>{}</tbody></table></div>",
            data.get("row_count", len(rows)),
            header,
            body,
        )


@admin.register(Submission)
class SubmissionAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "task", "status", "created_at")
    list_filter = ("status", "created_at")
    search_fields = ("user__email", "task__title", "sql")
    readonly_fields = ("user", "task", "sql", "status", "error", "created_at")


@admin.register(TaskAttempt)
class TaskAttemptAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "task", "solved_at")
    list_filter = ("solved_at",)
    search_fields = ("user__email", "task__title")


@admin.register(HintPurchase)
class HintPurchaseAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "task", "created_at")
    list_filter = ("created_at",)
    search_fields = ("user__email", "task__title")
