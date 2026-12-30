from django.urls import path

from . import views

urlpatterns = [
    path("transactions/bulk", views.bulk_create_transactions),
    path("transactions/<int:transaction_id>/reverse", views.reverse_transaction),
    path("clients/<str:client_ref>/balance", views.get_client_balance),
    path("clients/<str:client_ref>/history", views.get_transaction_history),
    path("clients/<str:client_ref>/summary", views.get_monthly_summary),
]
