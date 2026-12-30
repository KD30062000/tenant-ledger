from django.urls import path

from . import views

urlpatterns = [
    path("transactions/bulk", views.bulk),
]
