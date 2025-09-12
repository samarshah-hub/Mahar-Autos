from django.shortcuts import render, redirect, get_object_or_404
from django.http import HttpResponse
from .models import Category, Product, CartItem, Order, OrderItem, Payment, TeamMember
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import logout
from django.views.decorators.http import require_GET
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from django.views.decorators.csrf import csrf_exempt
from .forms import ContactForm
import stripe
from django.conf import settings
import logging

logger = logging.getLogger(__name__)

stripe.api_key = settings.STRIPE_SECRET_KEY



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
            payment.save()

            order_items = OrderItem.objects.filter(order=order)
            for item in order_items:
                    product = item.product
                    if product.stock >= item.quantity:  # avoid negative stock
                        product.stock -= item.quantity
                    else:
                        product.stock = 0
                    product.save()
            CartItem.objects.filter(user=request.user).delete()
            return redirect('order_success', order_id=order.id)

        elif payment.payment_method == 'CARD':
            try:
                checkout_session = stripe.checkout.Session.create(
                    payment_method_types=['card'],
                    line_items=[
                        {
                            'price_data': {
                                'currency': 'usd',
                                'product_data': {
                                    'name': f'Order #{order.id}',
                                },
                                'unit_amount': int(order.total_price * 100),
                            },
                            'quantity': 1,
                        },
                    ],
                    mode='payment',
                    client_reference_id=order.id,
                    success_url=request.build_absolute_uri(
                        f'/order-success/{order.id}/'
                    ) + '?session_id={CHECKOUT_SESSION_ID}',
                    cancel_url=request.build_absolute_uri(
                        f'/cancel/{order.id}/'
                    ),
                    metadata={
                        'order_id': order.id,      # Our order ID
                        'payment_id': payment.id   # Our payment ID
                    }
                )
                payment.stripe_session_id = checkout_session.id
                payment.save()

                return redirect(checkout_session.url, code=303)
            except Exception as e:
                payment.payment_status = 'Failed'
                payment.save()

                return render(request, 'payment.html', {
                    'order': order, 
                    'error': 'There was an error processing your payment. Please try again.'
                })

    return render(request, 'payment.html', {'order': order})


@login_required
def order_success(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)
    
    session_id = request.GET.get('session_id')
    if not session_id:
        # If no session_id, just show the order page without updating anything
        return render(request, "order_success.html", {"order": order})
    
    try:
        # Retrieve the Stripe session
        session = stripe.checkout.Session.retrieve(session_id)
        
        # Verify this session belongs to the current user's order
        # (Add this check for security)
        if str(order.id) != session.metadata.get('order_id', ''):
            messages.error(request, "Invalid session for this order.")
            return render(request, "order_success.html", {"order": order})
        
        # Check if payment was successful
        if session.payment_status == 'paid':
            # Use get_or_create to handle cases where payment doesn't exist yet
            payment, created = Payment.objects.get_or_create(
                order=order,
                defaults={
                    'session_id': session_id,
                    'amount': order.total_price,
                    'payment_status': 'Completed'
                }
            )
            
            # If payment already existed, update its status
            if not created:
                payment.payment_status = 'Completed'
                payment.session_id = session_id
                payment.save()
            
            # Update product stock levels
            order_items = OrderItem.objects.filter(order=order)
            for item in order_items:
                product = item.product
                if product.stock >= item.quantity:
                    product.stock -= item.quantity
                else:
                    # Handle insufficient stock (set to 0 and log the issue)
                    product.stock = 0
                    logger.warning(f"Insufficient stock for product {product.id}")
                product.save()
            
            # Empty the user's cart
            CartItem.objects.filter(user=request.user).delete()
            
            # Update order status if needed
            if order.status != 'Completed':
                order.status = 'Completed'
                order.save()
            
            messages.success(request, "Payment completed successfully!")
            return render(request, "order_success.html", {"order": order})
        else:
            # Payment not completed yet
            messages.info(request, "Your payment is still processing. We'll update you when it's complete.")
            return render(request, "order_success.html", {"order": order})
            
    except Payment.DoesNotExist:
        # This happens if Payment.objects.get() fails
        messages.error(request, "Payment record not found. Please contact support.")
        logger.error(f"Payment not found for session {session_id} and order {order_id}")
    except stripe.error.StripeError as e:
        # Handle Stripe API errors
        messages.error(request, "Error verifying payment with Stripe. Please contact support if this persists.")
        logger.error(f"Stripe error in order_success: {str(e)}")
    except Exception as e:
        # Handle any other unexpected errors
        messages.error(request, "An unexpected error occurred. Our team has been notified.")
        logger.error(f"Unexpected error in order_success: {str(e)}")
    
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


