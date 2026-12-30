from django.urls import path

from . import views

urlpatterns = [
    path("transactions/bulk", views.bulk),
    path("transactions/<int:pk>/reverse", views.reverse),
    path("clients/<str:ref>/balance", views.balance),
    path("clients/<str:ref>/history", views.history),
    path("clients/<str:ref>/summary", views.summary),
]
