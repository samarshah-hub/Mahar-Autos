from django.urls import path
from . import  manager_views

urlpatterns = [
    path('manager_dashboard', manager_views.manager_dashboard, name='manager_dashboard'),
]
