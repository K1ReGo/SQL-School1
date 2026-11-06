
from django.conf import settings
from django.db import models


class Task(models.Model):
    DIFFICULTY = [
        ("easy", "Лёгкая"),
        ("medium", "Средняя"),
        ("hard", "Сложная"),
    ]

    title = models.CharField(max_length=200)
    description = models.TextField(
        help_text="Что нужно сделать (текст задания)"
    )
    difficulty = models.CharField(
        max_length=10,
        choices=DIFFICULTY,
        default="easy"
    )
    points = models.PositiveIntegerField(default=10)
    penalty = models.PositiveIntegerField(default=3)

    reference_sql = models.TextField(
        help_text="Эталонный SQL-запрос"
    )

    # Снимок результата эталонного запроса
    expected_result = models.JSONField(
        default=dict,
        blank=True,
        editable=False
    )

    hint = models.TextField(blank=True)

    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["difficulty", "order", "id"]

    def __str__(self):
        return self.title


class Submission(models.Model):
    STATUS = [
        ("ok", "Верно"),
        ("wrong", "Неверно"),
        ("error", "Ошибка SQL"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="submissions"
    )

    task = models.ForeignKey(
        Task,
        on_delete=models.CASCADE,
        related_name="submissions"
    )

    sql = models.TextField()

    status = models.CharField(
        max_length=8,
        choices=STATUS
    )

    error = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user} — {self.task}"


class TaskAttempt(models.Model):
    """Хранит информацию о решённых заданиях."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE
    )

    task = models.ForeignKey(
        Task,
        on_delete=models.CASCADE
    )

    solved_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("user", "task")

    def __str__(self):
        return f"{self.user} — {self.task}"


class HintPurchase(models.Model):
    """Хранит информацию о купленных подсказках."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE
    )

    task = models.ForeignKey(
        Task,
        on_delete=models.CASCADE
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("user", "task")

    def __str__(self):
        return f"{self.user} — подсказка: {self.task}"
