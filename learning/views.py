from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q, F
from django.shortcuts import render, get_object_or_404, redirect

from .models import Task, Submission, TaskAttempt, HintPurchase
from .services import check_submission, execute_readonly_query, SQLExecutionError
from .campaign import campaign_progress

HINT_COST = 5


@login_required
def task_list(request):
    tasks = Task.objects.all()
    search = request.GET.get("q", "").strip()
    difficulty = request.GET.get("difficulty", "").strip()

    if search:
        tasks = tasks.filter(Q(title__icontains=search) | Q(description__icontains=search))
    if difficulty in ("easy", "medium", "hard"):
        tasks = tasks.filter(difficulty=difficulty)

    solved_ids = set(
        TaskAttempt.objects.filter(user=request.user).values_list("task_id", flat=True)
    )
    total_tasks = Task.objects.count()
    solved_count = len(solved_ids)
    next_task = Task.objects.exclude(pk__in=solved_ids).first()

    return render(request, "learning/task_list.html", {
        "tasks": tasks,
        "solved_ids": solved_ids,
        "solved_count": solved_count,
        "total_tasks": total_tasks,
        "search": search,
        "selected_difficulty": difficulty,
        "campaign": campaign_progress(solved_count, total_tasks),
        "next_task": next_task,
    })



@login_required
def task_detail(request, pk):
    task = get_object_or_404(Task, pk=pk)

    result = None
    error = None
    rows = None
    cols = None
    user_sql = ""

    has_hint = HintPurchase.objects.filter(
        user=request.user, task=task
    ).exists()

    solved = TaskAttempt.objects.filter(
        user=request.user, task=task
    ).exists()

    expected_rows = None
    expected_cols = None

    # Показываем эталонный результат только после покупки подсказки
    if has_hint:
        try:
            expected_rows, expected_cols = execute_readonly_query(
                task.reference_sql
            )
        except SQLExecutionError as exc:
            error = f"Ошибка эталонного запроса: {exc}"

    if request.method == "POST":
        user_sql = request.POST.get("sql", "").strip()
        action = request.POST.get("action", "execute")

        if action == "execute":
            # Только выполнение запроса — без проверки и штрафов
            try:
                rows, cols = execute_readonly_query(user_sql)
                result = "executed"
            except SQLExecutionError as exc:
                error = str(exc)
                result = "execution_error"

        elif action == "check":
            # Проверка решения
            ok, message, rows, cols = check_submission(
                user_sql,
                task.reference_sql
            )

            is_output_mismatch = (
                message ==
                "Запрос выполнен, но его вывод отличается от ожидаемого."
            )

            if ok:
                Submission.objects.create(
                    user=request.user,
                    task=task,
                    sql=user_sql,
                    status="ok",
                    error=""
                )

                result = "ok"

                with transaction.atomic():
                    _, created = TaskAttempt.objects.get_or_create(
                        user=request.user,
                        task=task
                    )

                    if created:
                        user_model = get_user_model()

                        user_model.objects.filter(
                            pk=request.user.pk
                        ).update(
                            points=F("points") + task.points
                        )

                        request.user.refresh_from_db(
                            fields=["points"]
                        )

                        messages.success(
                            request,
                            f"Отлично! Получено +{task.points} очков."
                        )
                    else:
                        messages.info(
                            request,
                            "Задание уже выполнено. "
                            "Повторные очки не начисляются."
                        )

                solved = True

            else:
                status = "wrong" if is_output_mismatch else "error"

                Submission.objects.create(
                    user=request.user,
                    task=task,
                    sql=user_sql,
                    status=status,
                    error=message
                )

                result = "wrong"
                error = message

                if is_output_mismatch:
                    with transaction.atomic():
                        user_model = get_user_model()

                        user = user_model.objects.select_for_update().get(
                            pk=request.user.pk
                        )

                        user.points = max(
                            0,
                            user.points - task.penalty
                        )

                        user.save(update_fields=["points"])

                        request.user.points = user.points

                    messages.warning(
                        request,
                        f"Неверный результат. "
                        f"Штраф: −{task.penalty} очков."
                    )
                else:
                    messages.error(request, message)

    return render(
        request,
        "learning/task_detail.html",
        {
            "task": task,
            "user_sql": user_sql,
            "result": result,
            "error": error,
            "rows": rows,
            "cols": cols,
            "has_hint": has_hint,
            "hint_cost": HINT_COST,
            "solved": solved,
            "expected_rows": expected_rows,
            "expected_cols": expected_cols,
        }
    )



@login_required
def buy_hint(request, pk):
    if request.method != "POST":
        return redirect("learning:task_detail", pk=pk)

    task = get_object_or_404(Task, pk=pk)
    if not task.hint:
        messages.error(request, "К этому заданию подсказка не добавлена.")
        return redirect("learning:task_detail", pk=pk)

    with transaction.atomic():
        user_model = get_user_model()
        user = user_model.objects.select_for_update().get(pk=request.user.pk)
        purchase, created = HintPurchase.objects.get_or_create(user=user, task=task)

        if not created:
            messages.info(request, "Подсказка уже открыта.")
        elif user.points < HINT_COST:
            purchase.delete()
            messages.error(request, f"Недостаточно очков. Необходимо {HINT_COST}.")
        else:
            user.points -= HINT_COST
            user.save(update_fields=["points"])
            request.user.points = user.points
            messages.success(request, "Подсказка успешно приобретена!")

    return redirect("learning:task_detail", pk=pk)


def schema_view(request):
    return render(request, "learning/schema.html")


def about_data(request):
    return render(request, "learning/about_data.html")
