from django.conf import settings
from django.db import models


class Task(models.Model):
    DIFFICULTY = [
        ("easy", "Лёгкая"),
        ("medium", "Средняя"),
        ("hard", "Сложная"),
    ]
    title = models.CharField(max_length=200)
    description = models.TextField(help_text="Что нужно сделать (текст задания)")
    difficulty = models.CharField(max_length=10, choices=DIFFICULTY, default="easy")
    points = models.PositiveIntegerField(default=10, help_text="Сколько очков даётся за решение")
    penalty = models.PositiveIntegerField(default=3, help_text="Штраф за неверный ответ")
    reference_sql = models.TextField(help_text="Эталонный SQL (правильный ответ)")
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
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                             related_name="submissions")
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="submissions")
    sql = models.TextField()
    status = models.CharField(max_length=8, choices=STATUS)
    error = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class TaskAttempt(models.Model):
    """Отдельно храним, решена ли задача — чтобы не начислять очки повторно."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    task = models.ForeignKey(Task, on_delete=models.CASCADE)
    solved_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("user", "task")

class HintPurchase(models.Model):
    """Запоминает, что ученик купил подсказку к задаче."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    task = models.ForeignKey(Task, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("user", "task")