from .models import get_or_create_cart

def cart_count(request):
    """Add cart count to all templates"""
    cart_count = 0
    if request.user.is_authenticated:
        from .models import Cart
        try:
            cart = Cart.objects.get(user=request.user)
            cart_count = cart.get_total_items()
        except Cart.DoesNotExist:
            pass
    else:
        # For anonymous users, check session
        session_key = request.session.session_key
        if session_key:
            from .models import Cart
            try:
                cart = Cart.objects.get(session_key=session_key)
                cart_count = cart.get_total_items()
            except Cart.DoesNotExist:
                pass
    
    return {
        'cart_count': cart_count
    }