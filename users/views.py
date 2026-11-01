from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect
from django.core.paginator import Paginator

from .forms import LoginForm, RegistrationForm
from .models import User


def register(request):
    if request.user.is_authenticated:
        return redirect("/learning/tasks/")
    form = RegistrationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("/users/login/")
    return render(request, "users/register.html", {"form": form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect("/learning/tasks/")
    form = LoginForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        login(request, form.cleaned_data["user"])
        return redirect("/learning/tasks/")
    return render(request, "users/login.html", {"form": form})


def logout_view(request):
    logout(request)
    return redirect("/users/login/")


@login_required
def profile(request):
    return render(request, "users/profile.html", {"user": request.user})


def rating(request):
    users = User.objects.order_by("-points")[:50]
    paginator = Paginator(users, 20)
    page_obj = paginator.get_page(request.GET.get("page"))
    return render(request, "users/rating.html", {"page_obj": page_obj})