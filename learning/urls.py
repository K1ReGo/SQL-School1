from django.urls import path
from . import views

urlpatterns = [
    path("tasks/", views.task_list, name="task_list"),
    path("tasks/<int:pk>/", views.task_detail, name="task_detail"),
    path("tasks/<int:pk>/buy-hint/", views.buy_hint, name="buy_hint"),
    path("schema/", views.schema_view, name="schema"),
    path("about-data/", views.about_data, name="about_data"),
]
