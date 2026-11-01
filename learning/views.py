from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import render, get_object_or_404, redirect

from .models import Task, Submission, TaskAttempt, HintPurchase
from .services import check_submission, FORBIDDEN
from users.models import User

HINT_COST = 5  # Стоимость подсказки в очках


@login_required
def task_list(request):
    tasks = Task.objects.all()
    solved_ids = set(
        TaskAttempt.objects.filter(user=request.user).values_list("task_id", flat=True)
    )
    return render(request, "learning/task_list.html", {
        "tasks": tasks,
        "solved_ids": solved_ids,
    })


@login_required
def task_detail(request, pk):
    task = get_object_or_404(Task, pk=pk)
    result, error, rows, cols = None, None, None, None
    user_sql = ""

    # Проверяем, куплена ли подсказка
    has_hint = HintPurchase.objects.filter(user=request.user, task=task).exists()

    if request.method == "POST":
        user_sql = request.POST.get("sql", "").strip()

        if FORBIDDEN.search(user_sql):
            error = "Разрешены только SELECT-запросы."
        else:
            ok, msg, rows, cols = check_submission(user_sql, task.reference_sql)

            # логируем попытку
            status = "ok" if ok else ("error" if msg.startswith("Ошибка") else "wrong")
            Submission.objects.create(
                user=request.user, task=task, sql=user_sql,
                status=status, error="" if ok else msg,
            )

            if ok:
                result = "ok"
                with transaction.atomic():
                    _, created = TaskAttempt.objects.get_or_create(
                        user=request.user, task=task
                    )
                    if created:
                        request.user.points += task.points
                        request.user.save(update_fields=["points"])
                        messages.success(request, f"✅ +{task.points} очков!")
                    else:
                        messages.info(request, "Задача уже была решена ранее.")
            else:
                result = "wrong"
                request.user.points = max(0, request.user.points - task.penalty)
                request.user.save(update_fields=["points"])
                messages.warning(request, f"❌ -{task.penalty} очков. {msg}")

    return render(request, "learning/task_detail.html", {
        "task": task,
        "user_sql": user_sql,
        "result": result,
        "error": error,
        "rows": rows,
        "cols": cols,
        "has_hint": has_hint,
        "hint_cost": HINT_COST,
    })


@login_required
def buy_hint(request, pk):
    if request.method == "POST":
        task = get_object_or_404(Task, pk=pk)
        user = request.user

        if not task.hint:
            messages.error(request, "К этой задаче нет подсказки.")
            return redirect("learning:task_detail", pk=pk)

        if HintPurchase.objects.filter(user=user, task=task).exists():
            messages.info(request, "Вы уже купили эту подсказку.")
            return redirect("learning:task_detail", pk=pk)

        if user.points < HINT_COST:
            messages.error(request, f"Недостаточно очков! Нужно {HINT_COST} ⭐.")
            return redirect("learning:task_detail", pk=pk)

        # Списываем очки и сохраняем покупку
        with transaction.atomic():
            user.points -= HINT_COST
            user.save(update_fields=["points"])
            HintPurchase.objects.create(user=user, task=task)

        messages.success(request, f"Подсказка куплена за {HINT_COST} ⭐!")
        return redirect("learning:task_detail", pk=pk)
    return redirect("learning:task_list")


def schema_view(request):
    return render(request, "learning/schema.html")