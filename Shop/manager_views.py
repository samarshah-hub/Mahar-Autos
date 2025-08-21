from django.contrib.auth.decorators import user_passes_test
from .models import Category, Product, CartItem, Order, OrderItem, Payment
from django.shortcuts import render, redirect, get_object_or_404


def is_manager(user):
    return user.is_authenticated and user.groups.filter(name='Manager').exists()

@user_passes_test(is_manager)
def manager_dashboard(request):
    products = Product.objects.all()
    return render(request, 'manager-dashboard.html', {'products':products})

@user_passes_test(is_manager, login_url='/not-authorized/')
def manager_dashboard(request):
    return render(request, 'unauthorized.html')


