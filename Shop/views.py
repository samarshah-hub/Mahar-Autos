from django.shortcuts import render, redirect, get_object_or_404
from django.http import HttpResponse
from .models import Category, Product, CartItem, Order, OrderItem, Payment, TeamMember
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import logout
from django.views.decorators.http import require_GET
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from .forms import ContactForm



# Create your views here.

def home(request):
    is_manager = request.user.groups.filter(name='Manager').exists() if request.user.is_authenticated else False
    categories = Category.objects.all()
    featured_products = Product.objects.order_by('-id')[:3]
    promotion_category = Category.objects.filter(name='Engine Oils').first
    context = {
        'categories':categories,
        'products':featured_products,
        'promotion_category': promotion_category,
        'is_manager': is_manager,

    }

    return render(request, 'home.html', context)

def products(request):
    categories = Category.objects.all()
    selected_category = request.GET.get('category')

    if selected_category:
        try:
            selected_category = int(selected_category)
            products = Product.objects.filter(category_id=selected_category)
        except ValueError:
            selected_category = None
            products = Product.objects.all()
    else:
        selected_category = None
        products = Product.objects.all()

    return render(request, 'product.html', {
        'categories': categories,
        'products': products,
        'selected_category': selected_category
    })

def product_detail(request, pk):
    product = get_object_or_404(Product, pk=pk)
    return render(request, 'product-detail.html', {'product': product})

def signup_view(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('login')
        else:
            # Form is invalid — show form with errors
            return render(request, 'signup.html', {'form': form})
    else:
        form = UserCreationForm()
        return render(request, 'signup.html', {'form': form})
    
@require_GET
def custom_logout(request):
    logout(request)
    return redirect('product')    


@login_required
def add_to_cart(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    if product.stock <= 0:
        messages.error(request, "Sorry, this product is out of stock.")
        return redirect('product_detail', product_id=product.id)

    cart_item, created = CartItem.objects.get_or_create(
        user=request.user,
        product=product
    )
    if not created:
        if cart_item.quantity < product.stock:
            cart_item.quantity += 1
            cart_item.save()
        else:
            messages.warning(request, f"Only {product.stock} items available.")
    else:
        if product.stock > 0:
            cart_item.quantity = 1
            cart_item.save()
        else:
            messages.error(request, "Sorry, this product is out of stock.")
            cart_item.delete()  # Remove the cart item if no stock

    return redirect('view_cart')

@login_required
def view_cart(request):
    cart_items = CartItem.objects.filter(user=request.user)
    total_price = sum(item.get_total_price() for item in cart_items)

    return render(request, 'cart.html', {
        'cart_items': cart_items,
        'total_price': total_price
    })

    

@login_required
def remove_from_cart(request, item_id):
    item = get_object_or_404(CartItem, id=item_id, user=request.user)
    item.delete()
    return redirect('view_cart')

@login_required
def update_cart_quantity(request, item_id):
    item = get_object_or_404(CartItem, id=item_id, user=request.user)

    if request.method == 'POST':
        new_quantity = int(request.POST.get('quantity', 1))

        if new_quantity <= 0:
            # Remove from cart if quantity is 0 or less
            item.delete()
            messages.info(request, f"{item.product.name} removed from your cart.")
        elif new_quantity <= item.product.stock:
            # Update if stock is sufficient
            item.quantity = new_quantity
            item.save()
            messages.success(request, "Cart updated successfully.")
        else:
            # Stock insufficient
            messages.warning(
                request,
                f"Only {item.product.stock} units of {item.product.name} available."
            )

    return redirect('view_cart')

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from .models import Order, Payment

@login_required
def checkout(request):
    cart_items = CartItem.objects.filter(user=request.user)
    total_price = sum(item.get_total_price() for item in cart_items)

    if request.method == 'POST':
        order = Order.objects.create(user=request.user, total_price=total_price)

        for item in cart_items:
            OrderItem.objects.create(
                order=order,
                product=item.product,
                quantity=item.quantity,
                price=item.product.price
            )

        
        return redirect('payment_page', order_id=order.id)

    return render(request, 'checkout.html', {'cart_items': cart_items, 'total_price': total_price})



def payment_view(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)

    if request.method == 'POST':
        method = request.POST.get('payment_method')
    
        payment = Payment.objects.create(
            order=order,
            payment_method=method,
            amount=order.total_price,
            payment_status='Pending'
        )
        if payment.payment_method=='COD':
            payment.payment_status='Completed'
            order_items = OrderItem.objects.filter(order=order)
            for item in order_items:
                    product = item.product
                    if product.stock >= item.quantity:  # avoid negative stock
                        product.stock -= item.quantity
                    else:
                        product.stock = 0
                    product.save()

            # 2️⃣ Empty the user's cart
            CartItem.objects.filter(user=request.user).delete()
            payment.save()
            return redirect('order_success', order_id=order.id)
    
    return render(request, 'payment.html', {'order': order})

@login_required
def order_success(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)
    return render(request, "order_success.html", {"order": order})

@login_required
def order_status(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)
    return render(request, 'order_status.html', {'order': order})

def about(request):
    founder = TeamMember.objects.filter(role="Founder")
    team = TeamMember.objects.filter(role="Team")
    return render(request, "about.html", {"founder": founder, "team": team})


def contact(request):
    if request.method == "POST":
        form = ContactForm(request.POST)
        if form.is_valid():
            # You can save it to DB or send email
            name = form.cleaned_data['name']
            email = form.cleaned_data['email']
            message = form.cleaned_data['message']

            # Just showing success for now
            messages.success(request, f"Thanks {name}, we received your message!")
            return redirect('contact')
    else:
        form = ContactForm()

    return render(request, "contact.html", {"form": form})


