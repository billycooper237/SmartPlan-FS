from django.urls import path
from . import views

app_name = 'dashboard'  # Ajout du namespace

urlpatterns = [
    path('admin_dashboard/', views.admin_dashboard, name='admin_dashboard'),
]