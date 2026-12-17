from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import render, redirect
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import ensure_csrf_cookie

from .forms import LoginForm, RegistrationForm, ProfileForm
from .models import User
from learning.models import Task, TaskAttempt, Submission
from learning.campaign import campaign_progress


@ensure_csrf_cookie
def register(request):
    if request.user.is_authenticated:
        return redirect("learning:task_list")

    form = RegistrationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(
            request,
            "Регистрация завершена. Теперь войдите в свой личный кабинет.",
        )
        return redirect("users:login")

    return render(request, "users/register.html", {"form": form})


@ensure_csrf_cookie
def login_view(request):
    if request.user.is_authenticated:
        return redirect("learning:task_list")

    form = LoginForm(request.POST or None, request=request)
    if request.method == "POST" and form.is_valid():
        user = form.cleaned_data["user"]
        login(request, user)

        messages.success(request, f"Добро пожаловать, {user.name}!")
        next_url = request.POST.get("next") or request.GET.get("next")
        if next_url and url_has_allowed_host_and_scheme(
            next_url,
            allowed_hosts={request.get_host()},
            require_https=request.is_secure(),
        ):
            return redirect(next_url)
        return redirect("learning:task_list")

    return render(
        request,
        "users/login.html",
        {"form": form, "next": request.GET.get("next", "")},
    )


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, "Вы вышли из своего аккаунта.")
    return redirect("users:login")


@login_required
def profile(request):
    user = request.user
    form = ProfileForm(
        request.POST or None,
        request.FILES or None,
        instance=user,
    )

    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Ваш профиль успешно обновлён.")
        return redirect("users:profile")

    solved_count = TaskAttempt.objects.filter(user=user).count()
    total_tasks = Task.objects.count()
    submissions_count = Submission.objects.filter(user=user).count()
    progress_percent = round(solved_count / total_tasks * 100) if total_tasks else 0

    return render(
        request,
        "users/profile.html",
        {
            "form": form,
            "user": user,
            "solved_count": solved_count,
            "total_tasks": total_tasks,
            "submissions_count": submissions_count,
            "progress_percent": progress_percent,
            "campaign": campaign_progress(solved_count, total_tasks),
        },
    )


def rating(request):
    users = User.objects.order_by("-points", "surname", "name")
    paginator = Paginator(users, 20)
    page_obj = paginator.get_page(request.GET.get("page"))
    return render(request, "users/rating.html", {"page_obj": page_obj})
