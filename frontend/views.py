from datetime import datetime, timezone, timedelta
from django.utils import timezone 
import json
import uuid
import re
from django.shortcuts import render, get_object_or_404, redirect
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q, Sum, Avg, Count, Min, Max
from django.contrib.auth import authenticate, login
from django.core.paginator import Paginator
from .models import (
    Product, Category, Cart, CartItem, Order, OrderItem, ShipmentTracking, Wishlist, ProductReview,
    ContactMessage, NewsletterSubscriber, get_or_create_cart, Shipment, Courier
)


# ===================================
# AUTHENTICATION
# ===================================

def admin_login(request):
    """Custom admin login page"""
    if request.user.is_authenticated and request.user.is_staff:
        return redirect('/admin/')
    
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        remember = request.POST.get('remember')
        
        user = authenticate(request, username=username, password=password)
        
        if user is not None and user.is_staff:
            login(request, user)
            
            if not remember:
                request.session.set_expiry(0)
            else:
                request.session.set_expiry(1209600)
            
            messages.success(request, 'Welcome back, Admin!')
            return redirect('/admin/')
        else:
            messages.error(request, 'Invalid credentials or insufficient permissions.')
    
    return render(request, 'frontend/admin_login.html')


# ===================================
# MAIN PAGES
# ===================================
def home(request):
    """Enhanced home view with dynamic content"""
    featured_products = Product.objects.filter(is_featured=True, is_active=True)[:8]
    on_sale_products = Product.objects.filter(is_on_sale=True, is_active=True)[:4]
    new_arrivals = Product.objects.filter(is_active=True).order_by('-created_at')[:4]
    
    # Get top rated products
    top_rated = Product.objects.filter(
        is_active=True,
        reviews__isnull=False
    ).annotate(
        avg_rating=Avg('reviews__rating')
    ).order_by('-avg_rating')[:4]
    
    # Get categories with product counts - FIXED: use 'products' instead of 'product'
    from django.db.models import Count
    categories = Category.objects.annotate(
        product_count=Count('products', filter=Q(products__is_active=True))
    ).filter(product_count__gt=0)[:6]
    
    # Cart count for authenticated users
    cart_count = 0
    if request.user.is_authenticated:
        cart = get_or_create_cart(request)
        cart_count = cart.get_total_items()
    
    context = {
        'featured_products': featured_products,
        'on_sale_products': on_sale_products,
        'new_arrivals': new_arrivals,
        'top_rated': top_rated,
        'categories': categories,
        'cart_count': cart_count,
    }
    return render(request, 'frontend/home.html', context)


def products(request):
    """Enhanced products view with better filtering and pagination"""
    products_list = Product.objects.filter(is_active=True)
    
    # Get filter parameters
    category = request.GET.get('category')
    search = request.GET.get('search')
    sort_by = request.GET.get('sort')
    min_price = request.GET.get('min_price')
    max_price = request.GET.get('max_price')
    in_stock = request.GET.get('in_stock')
    on_sale = request.GET.get('on_sale')
    
    # Apply filters
    if category and category != 'all':
        products_list = products_list.filter(category_type=category)
    
    if search:
        products_list = products_list.filter(
            Q(name__icontains=search) | 
            Q(description__icontains=search) |
            Q(category__name__icontains=search)
        )
    
    if min_price:
        try:
            products_list = products_list.filter(price__gte=float(min_price))
        except ValueError:
            pass
    
    if max_price:
        try:
            products_list = products_list.filter(price__lte=float(max_price))
        except ValueError:
            pass
    
    if in_stock == 'true':
        products_list = products_list.filter(stock__gt=0)
    
    if on_sale == 'true':
        products_list = products_list.filter(is_on_sale=True)
    
    # Apply sorting
    if sort_by == 'price-low':
        products_list = products_list.order_by('price')
    elif sort_by == 'price-high':
        products_list = products_list.order_by('-price')
    elif sort_by == 'name':
        products_list = products_list.order_by('name')
    elif sort_by == 'rating':
        products_list = products_list.annotate(
            avg_rating=Avg('reviews__rating')
        ).order_by('-avg_rating')
    else:
        products_list = products_list.order_by('-created_at')
    
    # Get price range for filter
    price_range = products_list.aggregate(
        min_price=Min('price'),
        max_price=Max('price')
    )
    
    # Pagination
    paginator = Paginator(products_list, 12)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'products': page_obj,
        'categories': Category.objects.all(),
        'current_category': category,
        'current_sort': sort_by,
        'search_query': search,
        'min_price_filter': min_price,
        'max_price_filter': max_price,
        'price_range': price_range,
        'in_stock_filter': in_stock == 'true',
        'on_sale_filter': on_sale == 'true',
        'total_products': products_list.count(),
    }
    return render(request, 'frontend/products.html', context)


def product_detail(request, slug):
    """Enhanced product detail view with review handling"""
    product = get_object_or_404(Product, slug=slug, is_active=True)
    
    # Get related products from same category
    related_products = Product.objects.filter(
        category=product.category, 
        is_active=True
    ).exclude(id=product.id)[:4]
    
    # Get product reviews
    reviews = product.reviews.select_related('user').all().order_by('-created_at')[:10]
    
    # Check if user can review (has purchased)
    can_review = False
    user_review = None
    if request.user.is_authenticated:
        has_purchased = OrderItem.objects.filter(
            order__user=request.user,
            product=product,
            order__status='delivered'
        ).exists()
        can_review = has_purchased
        user_review = product.reviews.filter(user=request.user).first()
    
    context = {
        'product': product,
        'related_products': related_products,
        'specs_list': product.get_specs_list(),
        'features_list': product.get_features_list(),
        'reviews': reviews,
        'reviews_count': reviews.count(),
        'average_rating': product.average_rating,
        'rating_distribution': product.get_rating_distribution() if hasattr(product, 'get_rating_distribution') else {},
        'can_review': can_review,
        'user_review': user_review,
    }
    return render(request, 'frontend/product_detail.html', context)


def category_products(request, slug):
    """Category products listing"""
    category = get_object_or_404(Category, slug=slug)
    products_list = Product.objects.filter(category=category, is_active=True)
    
    context = {
        'category': category,
        'products': products_list,
    }
    return render(request, 'frontend/category_products.html', context)


def categories(request):
    """All categories page"""
    categories_list = Category.objects.all()
    featured_products = Product.objects.filter(is_featured=True, is_active=True)[:4]
    
    context = {
        'categories': categories_list,
        'featured_products': featured_products,
    }
    return render(request, 'frontend/categories.html', context)


# ===================================
# CART FUNCTIONS
# ===================================

@csrf_exempt
def add_to_cart(request):
    """Add item to cart"""
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            product = get_object_or_404(Product, id=data['product_id'])
            
            cart = get_or_create_cart(request)
            
            cart_item, created = CartItem.objects.get_or_create(
                cart=cart,
                product=product,
                defaults={'quantity': data.get('quantity', 1)}
            )
            
            if not created:
                cart_item.quantity += data.get('quantity', 1)
                cart_item.save()
            
            return JsonResponse({
                'success': True,
                'cart_count': cart.get_total_items(),
                'cart_total': float(cart.get_total())
            })
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=400)
    
    return JsonResponse({'error': 'Invalid request'}, status=400)


def cart_view(request):
    """Cart page"""
    cart = get_or_create_cart(request)
    context = {
        'cart': cart,
        'cart_items': cart.items.select_related('product').all()
    }
    return render(request, 'frontend/cart.html', context)


@csrf_exempt
def update_cart(request):
    """Update cart items"""
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            cart = get_or_create_cart(request)
            
            for item_data in data.get('items', []):
                cart_item = cart.items.filter(id=item_data['id']).first()
                if cart_item:
                    if item_data['quantity'] > 0:
                        cart_item.quantity = item_data['quantity']
                        cart_item.save()
                    else:
                        cart_item.delete()
            
            return JsonResponse({
                'success': True,
                'cart_count': cart.get_total_items(),
                'cart_total': float(cart.get_total())
            })
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=400)
    
    return JsonResponse({'error': 'Invalid request'}, status=400)


@csrf_exempt
def remove_from_cart(request):
    """Remove item from cart"""
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            product_id = data.get('product_id')
            
            cart = get_or_create_cart(request)
            
            cart_item = cart.items.filter(product_id=product_id).first()
            if cart_item:
                cart_item.delete()
                return JsonResponse({
                    'success': True,
                    'cart_count': cart.get_total_items(),
                    'cart_total': float(cart.get_total()),
                    'message': 'Item removed from cart'
                })
            else:
                return JsonResponse({
                    'success': False,
                    'error': 'Item not found in cart'
                }, status=404)
                
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': str(e)
            }, status=400)
    
    return JsonResponse({'error': 'Invalid request'}, status=400)


def get_cart_data(request):
    """Get cart data for AJAX requests"""
    try:
        cart = get_or_create_cart(request)
        
        items = []
        for item in cart.items.select_related('product').all():
            items.append({
                'id': item.id,
                'product_id': item.product.id,
                'name': item.product.name,
                'slug': item.product.slug,
                'price': float(item.product.price),
                'quantity': item.quantity,
                'image_url': item.product.image_url if item.product.image_url else '/static/img/default.jpg',
                'total': float(item.product.price * item.quantity)
            })
        
        total = cart.get_total()
        total_items = cart.get_total_items()
        subtotal = total
        
        # Calculate shipping (example: free over $50)
        shipping = 0.00
        if total < 50 and total > 0:
            shipping = 5.99
        
        # Calculate tax (example: 10%)
        tax = total * 0.10
        
        grand_total = total + shipping + tax
        
        return JsonResponse({
            'success': True,
            'items': items,
            'total': f"{total:.2f}",
            'total_items': total_items,
            'subtotal': f"{subtotal:.2f}",
            'shipping': f"{shipping:.2f}",
            'tax': f"{tax:.2f}",
            'grand_total': f"{grand_total:.2f}",
            'free_shipping_threshold': 50,
            'free_shipping_remaining': f"{max(0, 50 - total):.2f}" if total < 50 else None
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


# ===================================
# CHECKOUT & ORDERS
# ===================================

@login_required
def checkout(request):
    """Checkout page"""
    cart = get_or_create_cart(request)
    
    if cart.get_total_items() == 0:
        messages.error(request, 'Your cart is empty')
        return redirect('cart')
    
    if request.method == 'POST':
        # Generate order number
        order_number = f"ORD-{uuid.uuid4().hex[:8].upper()}"
        
        # Calculate estimated delivery date
        today = timezone.now().date()
        estimated_delivery = today + timedelta(days=7)
        
        # Adjust for weekends
        if estimated_delivery.weekday() == 5:  # Saturday
            estimated_delivery += timedelta(days=2)
        elif estimated_delivery.weekday() == 6:  # Sunday
            estimated_delivery += timedelta(days=1)
        
        # Create the order
        order = Order.objects.create(
            user=request.user,
            order_number=order_number,
            full_name=request.POST.get('full_name'),
            email=request.POST.get('email'),
            phone=request.POST.get('phone'),
            address=request.POST.get('address'),
            city=request.POST.get('city'),
            notes=request.POST.get('notes', ''),
            total=cart.get_total(),
            estimated_delivery_date=estimated_delivery
        )
        
        # Create order items
        for cart_item in cart.items.all():
            OrderItem.objects.create(
                order=order,
                product=cart_item.product,
                variant=cart_item.variant,
                quantity=cart_item.quantity,
                price=cart_item.product.price
            )
        
        # Clear the cart
        cart.items.all().delete()
        
        messages.success(request, f'Order placed successfully! Order number: {order_number}')
        
        # Check payment method
        payment_method = request.POST.get('payment_method')
        
        if payment_method == 'mpesa':
            return redirect('initiate_mpesa_payment', order_number=order_number)
        else:
            return redirect('order_success', order_number=order_number)
    
    context = {
        'cart': cart,
        'cart_items': cart.items.select_related('product').all(),
        'user_profile': request.user
    }
    return render(request, 'frontend/checkout.html', context)


def order_success(request, order_number):
    """Order success page with delivery tracking information"""
    order = get_object_or_404(Order, order_number=order_number)
    
    # Calculate delivery progress
    delivery_progress = order.get_delivery_progress() if hasattr(order, 'get_delivery_progress') else 0
    
    # Calculate days remaining
    days_remaining = None
    if order.estimated_delivery_date and order.status != 'delivered':
        days_remaining = (order.estimated_delivery_date - timezone.now().date()).days
    
    context = {
        'order': order,
        'delivery_progress': delivery_progress,
        'days_remaining': days_remaining,
    }
    return render(request, 'frontend/order_success.html', context)


@login_required
def my_orders(request):
    """User orders list"""
    orders = Order.objects.filter(user=request.user).order_by('-created_at')
    return render(request, 'frontend/my_orders.html', {'orders': orders})


@login_required
def order_detail(request, order_number):
    """Enhanced order detail with delivery tracking"""
    try:
        order = Order.objects.get(order_number=order_number, user=request.user)
    except Order.DoesNotExist:
        messages.error(request, 'Order not found.')
        return redirect('my_orders')
    
    # Calculate delivery progress
    delivery_progress = order.get_delivery_progress() if hasattr(order, 'get_delivery_progress') else 0
    
    # Calculate days remaining
    days_remaining = None
    if order.estimated_delivery_date and order.status != 'delivered':
        days_remaining = (order.estimated_delivery_date - timezone.now().date()).days
    
    # Delivery timeline steps
    delivery_timeline = [
        {'status': 'pending', 'title': 'Order Confirmed', 'description': 'Your order has been confirmed'},
        {'status': 'processing', 'title': 'Processing', 'description': 'Your order is being prepared'},
        {'status': 'shipped', 'title': 'Shipped', 'description': 'Your order is on the way'},
        {'status': 'delivered', 'title': 'Delivered', 'description': 'Your order has been delivered'},
    ]
    
    # Determine current step index
    current_step = 0
    for i, step in enumerate(delivery_timeline):
        if step['status'] == order.status:
            current_step = i
            break
    
    context = {
        'order': order,
        'delivery_progress': delivery_progress,
        'days_remaining': days_remaining,
        'delivery_timeline': delivery_timeline,
        'current_step': current_step,
    }
    return render(request, 'frontend/order_detail.html', context)


# ===================================
# API ENDPOINTS FOR ENHANCED UX
# ===================================

@login_required
def api_cart_items(request):
    """API endpoint to get cart items for the cart drawer"""
    try:
        cart = get_or_create_cart(request)
        
        items = []
        for item in cart.items.select_related('product').all():
            items.append({
                'id': item.id,
                'product_id': item.product.id,
                'name': item.product.name,
                'price': float(item.product.price),
                'quantity': item.quantity,
                'image_url': item.product.image_url if item.product.image_url else '/static/img/default.jpg',
                'total': float(item.product.price * item.quantity)
            })
        
        total = cart.get_total()
        cart_count = cart.get_total_items()
        
        return JsonResponse({
            'success': True,
            'items': items,
            'total': float(total),
            'cart_count': cart_count,
            'subtotal': float(total),
            'shipping': 0.00,
            'tax': 0.00
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@login_required
@csrf_exempt
def api_update_cart(request):
    """API endpoint to update cart item quantity"""
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    
    try:
        data = json.loads(request.body)
        item_id = data.get('item_id')
        quantity = data.get('quantity')
        
        if not item_id or quantity is None:
            return JsonResponse({
                'success': False,
                'error': 'Missing required fields'
            }, status=400)
        
        cart = get_or_create_cart(request)
        cart_item = cart.items.filter(id=item_id).first()
        
        if not cart_item:
            return JsonResponse({
                'success': False,
                'error': 'Item not found in cart'
            }, status=404)
        
        if quantity > 0:
            cart_item.quantity = quantity
            cart_item.save()
        else:
            cart_item.delete()
        
        # Recalculate totals
        items = []
        for item in cart.items.select_related('product').all():
            items.append({
                'id': item.id,
                'product_id': item.product.id,
                'name': item.product.name,
                'price': float(item.product.price),
                'quantity': item.quantity,
                'image_url': item.product.image_url if item.product.image_url else '/static/img/default.jpg',
                'total': float(item.product.price * item.quantity)
            })
        
        total = cart.get_total()
        cart_count = cart.get_total_items()
        
        return JsonResponse({
            'success': True,
            'items': items,
            'total': float(total),
            'cart_count': cart_count,
            'message': 'Cart updated successfully'
        })
        
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': 'Invalid JSON'
        }, status=400)
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@login_required
@csrf_exempt
def api_remove_cart_item(request):
    """API endpoint to remove an item from cart"""
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    
    try:
        data = json.loads(request.body)
        item_id = data.get('item_id')
        
        if not item_id:
            return JsonResponse({
                'success': False,
                'error': 'Missing item_id'
            }, status=400)
        
        cart = get_or_create_cart(request)
        cart_item = cart.items.filter(id=item_id).first()
        
        if not cart_item:
            return JsonResponse({
                'success': False,
                'error': 'Item not found in cart'
            }, status=404)
        
        cart_item.delete()
        
        # Recalculate totals
        items = []
        for item in cart.items.select_related('product').all():
            items.append({
                'id': item.id,
                'product_id': item.product.id,
                'name': item.product.name,
                'price': float(item.product.price),
                'quantity': item.quantity,
                'image_url': item.product.image_url if item.product.image_url else '/static/img/default.jpg',
                'total': float(item.product.price * item.quantity)
            })
        
        total = cart.get_total()
        cart_count = cart.get_total_items()
        
        return JsonResponse({
            'success': True,
            'items': items,
            'total': float(total),
            'cart_count': cart_count,
            'message': 'Item removed from cart'
        })
        
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': 'Invalid JSON'
        }, status=400)
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


@csrf_exempt
def api_newsletter_subscribe(request):
    """API endpoint for newsletter subscription with AJAX"""
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    
    try:
        data = json.loads(request.body)
        email = data.get('email')
        
        if not email:
            return JsonResponse({
                'success': False,
                'message': 'Email address is required'
            }, status=400)
        
        # Validate email format
        email_regex = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        if not re.match(email_regex, email):
            return JsonResponse({
                'success': False,
                'message': 'Please enter a valid email address'
            }, status=400)
        
        subscriber, created = NewsletterSubscriber.objects.get_or_create(email=email)
        
        if created:
            return JsonResponse({
                'success': True,
                'message': 'Thank you for subscribing!'
            })
        else:
            return JsonResponse({
                'success': True,
                'message': 'You are already subscribed!'
            })
            
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'message': 'Invalid request'
        }, status=400)
    except Exception as e:
        return JsonResponse({
            'success': False,
            'message': str(e)
        }, status=400)


def api_product_search(request):
    """API endpoint for product search with autocomplete"""
    query = request.GET.get('q', '')
    limit = int(request.GET.get('limit', 10))
    
    if len(query) < 2:
        return JsonResponse({
            'success': True,
            'products': []
        })
    
    products = Product.objects.filter(
        Q(is_active=True) &
        (Q(name__icontains=query) | Q(description__icontains=query))
    )[:limit]
    
    results = []
    for product in products:
        results.append({
            'id': product.id,
            'name': product.name,
            'slug': product.slug,
            'price': float(product.price),
            'image_url': product.image_url if product.image_url else '/static/img/default.jpg',
            'category': product.category.name if product.category else None
        })
    
    return JsonResponse({
        'success': True,
        'products': results,
        'count': len(results)
    })


# ===================================
# USER ACCOUNT
# ===================================

@login_required
def my_account(request):
    """Enhanced account view with statistics"""
    orders = Order.objects.filter(user=request.user)
    
    total_orders = orders.count()
    wishlist_count = Wishlist.objects.filter(user=request.user).count()
    total_spent = orders.filter(status='delivered').aggregate(
        total=Sum('total')
    )['total'] or 0
    
    # Get recent orders (last 5)
    recent_orders = orders.order_by('-created_at')[:5]
    
    # Get pending orders count
    pending_orders = orders.filter(status='pending').count()
    
    # Get shipped orders count
    shipped_orders = orders.filter(status='shipped').count()
    
    if request.method == 'POST':
        user = request.user
        user.first_name = request.POST.get('first_name', '')
        user.last_name = request.POST.get('last_name', '')
        user.username = request.POST.get('username')
        user.email = request.POST.get('email')
        user.save()
        
        messages.success(request, 'Your account has been updated successfully!')
        return redirect('my_account')
    
    context = {
        'total_orders': total_orders,
        'wishlist_count': wishlist_count,
        'total_spent': total_spent,
        'recent_orders': recent_orders,
        'pending_orders': pending_orders,
        'shipped_orders': shipped_orders,
        'user_profile': request.user
    }
    return render(request, 'frontend/my_account.html', context)


# ===================================
# WISHLIST
# ===================================

@login_required
def wishlist(request):
    """User wishlist page"""
    wishlist_items = Wishlist.objects.filter(user=request.user).select_related('product')
    context = {
        'wishlist_items': wishlist_items
    }
    return render(request, 'frontend/wishlist.html', context)


@login_required
def add_to_wishlist(request, product_id):
    """Add product to wishlist"""
    product = get_object_or_404(Product, id=product_id, is_active=True)
    
    wishlist_item, created = Wishlist.objects.get_or_create(
        user=request.user,
        product=product
    )
    
    if created:
        messages.success(request, f'{product.name} added to your wishlist!')
    else:
        messages.info(request, f'{product.name} is already in your wishlist.')
    
    return redirect(request.META.get('HTTP_REFERER', 'wishlist'))


@login_required
def remove_from_wishlist(request, product_id):
    """Remove product from wishlist"""
    wishlist_item = Wishlist.objects.filter(user=request.user, product_id=product_id).first()
    
    if wishlist_item:
        product_name = wishlist_item.product.name
        wishlist_item.delete()
        messages.success(request, f'{product_name} removed from your wishlist.')
    
    return redirect('wishlist')


@login_required
def api_wishlist(request):
    """API endpoint to get wishlist items"""
    try:
        wishlist_items = Wishlist.objects.filter(user=request.user).select_related('product')
        
        items = []
        for item in wishlist_items:
            items.append({
                'id': item.product.id,
                'name': item.product.name,
                'slug': item.product.slug,
                'price': float(item.product.price),
                'image_url': item.product.image_url if item.product.image_url else '/static/img/default.jpg',
                'is_in_stock': item.product.stock > 0,
                'is_on_sale': item.product.is_on_sale,
                'sale_price': float(item.product.sale_price) if item.product.sale_price else None
            })
        
        return JsonResponse({
            'success': True,
            'items': items,
            'count': len(items)
        })
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)


# ===================================
# REVIEWS
# ===================================

@login_required
def add_review(request, product_id):
    """Add a review for a product"""
    product = get_object_or_404(Product, id=product_id, is_active=True)
    
    if request.method == 'POST':
        rating = request.POST.get('rating')
        comment = request.POST.get('comment')
        
        if rating and comment:
            # Check if user already reviewed this product
            existing_review = ProductReview.objects.filter(
                user=request.user, 
                product=product
            ).first()
            
            if existing_review:
                # Update existing review
                existing_review.rating = rating
                existing_review.comment = comment
                existing_review.save()
                messages.success(request, 'Your review has been updated!')
            else:
                # Check if user purchased this product
                has_purchased = OrderItem.objects.filter(
                    order__user=request.user,
                    product=product,
                    order__status='delivered'
                ).exists()
                
                # Create new review
                ProductReview.objects.create(
                    user=request.user,
                    product=product,
                    rating=rating,
                    comment=comment,
                    verified_purchase=has_purchased
                )
                messages.success(request, 'Thank you for your review!')
            
            # Update product rating
            if hasattr(product, 'update_rating'):
                product.update_rating()
        else:
            messages.error(request, 'Please provide both rating and comment.')
        
        return redirect('product_detail', slug=product.slug)


# ===================================
# CONTACT & INFO PAGES
# ===================================

def contact(request):
    """Contact page"""
    if request.method == 'POST':
        ContactMessage.objects.create(
            name=request.POST.get('name'),
            email=request.POST.get('email'),
            subject=request.POST.get('subject'),
            department=request.POST.get('department'),
            message=request.POST.get('message')
        )
        messages.success(request, 'Your message has been sent successfully!')
        return redirect('contact')
    
    return render(request, 'frontend/contact.html')


def newsletter_subscribe(request):
    """Newsletter subscription"""
    if request.method == 'POST':
        email = request.POST.get('email')
        if email:
            subscriber, created = NewsletterSubscriber.objects.get_or_create(email=email)
            if created:
                messages.success(request, 'Thank you for subscribing!')
            else:
                messages.info(request, 'You are already subscribed!')
        return redirect(request.META.get('HTTP_REFERER', '/'))
    
    return redirect('/')


def returns_policy(request):
    """Returns policy page"""
    return render(request, 'frontend/returns.html')


def shipping_info(request):
    """Shipping info page"""
    return render(request, 'frontend/shipping.html')


def our_story(request):
    """Our story page"""
    return render(request, 'frontend/our_story.html')


def support(request):
    """Support page"""
    return render(request, 'frontend/support.html')


def terms(request):
    """Terms and conditions page"""
    return render(request, 'frontend/terms.html')


def privacy(request):
    """Privacy policy page"""
    return render(request, 'frontend/privacy.html')


# ===================================
# TRACKING
# ===================================

def order_tracking(request):
    """Order tracking page"""
    order_number = request.GET.get('order_number')
    order = None
    shipment = None
    tracking_events = []
    
    if order_number:
        try:
            order = Order.objects.get(order_number=order_number)
            if request.user.is_authenticated and order.user != request.user:
                order = None
            else:
                if hasattr(order, 'shipment'):
                    shipment = order.shipment
                    tracking_events = shipment.tracking_events.all() if shipment else []
        except Order.DoesNotExist:
            order = None
    
    context = {
        'order': order,
        'shipment': shipment,
        'tracking_events': tracking_events,
        'order_number': order_number
    }
    return render(request, 'frontend/tracking.html', context)


def courier_tracking(request, tracking_number):
    """Direct tracking by tracking number"""
    shipment = get_object_or_404(Shipment, tracking_number=tracking_number)
    order = shipment.order
    
    if request.user.is_authenticated and order.user != request.user and not request.user.is_staff:
        messages.error(request, 'You do not have permission to view this shipment.')
        return redirect('home')
    
    tracking_events = shipment.tracking_events.all()
    
    context = {
        'shipment': shipment,
        'order': order,
        'tracking_events': tracking_events
    }
    return render(request, 'frontend/tracking_detail.html', context)


@login_required
def create_shipment(request, order_number):
    """Create shipment for an order (admin only)"""
    if not request.user.is_staff:
        messages.error(request, 'Unauthorized access.')
        return redirect('home')
    
    order = get_object_or_404(Order, order_number=order_number)
    
    if request.method == 'POST':
        courier_id = request.POST.get('courier')
        tracking_number = request.POST.get('tracking_number')
        estimated_delivery = request.POST.get('estimated_delivery')
        weight = request.POST.get('weight')
        dimensions = request.POST.get('dimensions')
        shipping_cost = request.POST.get('shipping_cost')
        
        courier = None
        if courier_id:
            courier = get_object_or_404(Courier, id=courier_id)
        
        shipment = Shipment.objects.create(
            order=order,
            courier=courier,
            tracking_number=tracking_number,
            estimated_delivery=estimated_delivery if estimated_delivery else None,
            weight=weight,
            dimensions=dimensions,
            shipping_cost=shipping_cost or 0,
            status='processing'
        )
        
        # Add initial tracking event
        ShipmentTracking.objects.create(
            shipment=shipment,
            event_type='created',
            description='Shipment created for your order',
            event_date=timezone.now()
        )
        
        # Update order status
        order.status = 'processing'
        order.save()
        
        messages.success(request, f'Shipment created for order {order.order_number}')
        return redirect('order_detail', order_number=order.order_number)
    
    couriers = Courier.objects.filter(is_active=True)
    context = {
        'order': order,
        'couriers': couriers
    }
    return render(request, 'frontend/create_shipment.html', context)


@login_required
def update_tracking(request, shipment_id):
    """Add tracking event to shipment (admin only)"""
    if not request.user.is_staff:
        messages.error(request, 'Unauthorized access.')
        return redirect('home')
    
    shipment = get_object_or_404(Shipment, id=shipment_id)
    
    if request.method == 'POST':
        event_type = request.POST.get('event_type')
        location = request.POST.get('location')
        description = request.POST.get('description')
        event_date = request.POST.get('event_date')
        
        tracking_event = ShipmentTracking.objects.create(
            shipment=shipment,
            event_type=event_type,
            location=location,
            description=description,
            event_date=event_date or timezone.now()
        )
        
        # Update shipment status if event indicates status change
        if event_type in ['picked_up', 'in_transit', 'out_for_delivery', 'delivered']:
            shipment.status = event_type
            shipment.save()
            
            if event_type == 'delivered':
                shipment.actual_delivery = timezone.now().date()
                shipment.save()
                
                # Update order status
                order = shipment.order
                order.status = 'delivered'
                order.save()
        
        messages.success(request, 'Tracking event added successfully')
        return redirect('order_detail', order_number=shipment.order.order_number)
    
    context = {
        'shipment': shipment,
        'event_types': ShipmentTracking.EVENT_TYPES
    }
    return render(request, 'frontend/update_tracking.html', context)


def api_tracking_status(request, order_number=None):
    """API endpoint to get tracking status"""
    if not order_number:
        return JsonResponse({
            'success': False,
            'error': 'Order number required'
        }, status=400)
    
    try:
        order = Order.objects.get(order_number=order_number)
        
        # Check permissions
        if request.user.is_authenticated and order.user != request.user and not request.user.is_staff:
            return JsonResponse({
                'success': False,
                'error': 'Unauthorized'
            }, status=403)
        
        tracking_data = {
            'order_number': order.order_number,
            'status': order.status,
            'created_at': order.created_at.isoformat(),
            'estimated_delivery': order.estimated_delivery_date.isoformat() if order.estimated_delivery_date else None,
            'delivery_progress': order.get_delivery_progress() if hasattr(order, 'get_delivery_progress') else 0,
        }
        
        # Add shipment details if available
        if hasattr(order, 'shipment'):
            shipment = order.shipment
            tracking_data['shipment'] = {
                'tracking_number': shipment.tracking_number,
                'courier': shipment.courier.name if shipment.courier else None,
                'status': shipment.status,
                'weight': shipment.weight,
                'shipping_cost': float(shipment.shipping_cost) if shipment.shipping_cost else 0
            }
            
            # Add tracking events
            events = []
            for event in shipment.tracking_events.all().order_by('-event_date'):
                events.append({
                    'status': event.event_type,
                    'description': event.description,
                    'location': event.location,
                    'date': event.event_date.isoformat()
                })
            tracking_data['tracking_events'] = events
        
        return JsonResponse({
            'success': True,
            'tracking': tracking_data
        })
        
    except Order.DoesNotExist:
        return JsonResponse({
            'success': False,
            'error': 'Order not found'
        }, status=404)
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=400)