from django.urls import path
from frontend import views_payment
from . import views

urlpatterns = [
    # ===================================
    # MAIN PAGES
    # ===================================
    path('', views.home, name='home'),
    path('products/', views.products, name='products'),
    path('product/<slug:slug>/', views.product_detail, name='product_detail'),
    path('category/<slug:slug>/', views.category_products, name='category_products'),
    path('categories/', views.categories, name='categories'),
    
    # ===================================
    # CART & CHECKOUT
    # ===================================
    path('cart/', views.cart_view, name='cart'),
    path('add-to-cart/', views.add_to_cart, name='add_to_cart'),
    path('update-cart/', views.update_cart, name='update_cart'),
    path('remove-from-cart/', views.remove_from_cart, name='remove_from_cart'),
    path('get-cart-data/', views.get_cart_data, name='get_cart_data'),
    path('checkout/', views.checkout, name='checkout'),
    path('order-success/<str:order_number>/', views.order_success, name='order_success'),
    
    # ===================================
    # API ENDPOINTS (for enhanced UX)
    # ===================================
    # Cart APIs
    path('api/cart/items/', views.api_cart_items, name='api_cart_items'),
    path('api/cart/update/', views.api_update_cart, name='api_update_cart'),
    path('api/cart/remove/', views.api_remove_cart_item, name='api_remove_cart_item'),
    
    # Wishlist APIs
    path('api/wishlist/', views.api_wishlist, name='api_wishlist'),
    
    # Product APIs
    path('api/product/search/', views.api_product_search, name='api_product_search'),
    
    # Newsletter API
    path('api/newsletter/subscribe/', views.api_newsletter_subscribe, name='api_newsletter_subscribe'),
    
    # Tracking API
    path('api/tracking/<str:order_number>/', views.api_tracking_status, name='api_tracking_status'),
    
    # ===================================
    # CONTACT & INFO
    # ===================================
    path('contact/', views.contact, name='contact'),
    path('newsletter-subscribe/', views.newsletter_subscribe, name='newsletter_subscribe'),
    path('returns/', views.returns_policy, name='returns'),
    path('shipping/', views.shipping_info, name='shipping'),
    path('our-story/', views.our_story, name='our_story'),
    path('support/', views.support, name='support'),
    path('terms/', views.terms, name='terms'),
    path('privacy/', views.privacy, name='privacy'),
    
    # ===================================
    # TRACKING
    # ===================================
    path('tracking/', views.order_tracking, name='tracking'),
    path('tracking/<str:tracking_number>/', views.courier_tracking, name='courier_tracking'),
    path('create-shipment/<str:order_number>/', views.create_shipment, name='create_shipment'),
    path('update-tracking/<int:shipment_id>/', views.update_tracking, name='update_tracking'),
    
    # ===================================
    # USER ACCOUNT
    # ===================================
    path('my-account/', views.my_account, name='my_account'),
    path('my-orders/', views.my_orders, name='my_orders'),
    path('order/<str:order_number>/', views.order_detail, name='order_detail'),
    path('wishlist/', views.wishlist, name='wishlist'),
    path('add-to-wishlist/<int:product_id>/', views.add_to_wishlist, name='add_to_wishlist'),
    path('remove-from-wishlist/<int:product_id>/', views.remove_from_wishlist, name='remove_from_wishlist'),
    
    # ===================================
    # REVIEWS
    # ===================================
    path('add-review/<int:product_id>/', views.add_review, name='add_review'),
    
    # ===================================
    # ADMIN & PAYMENT
    # ===================================
    path('admin-login/', views.admin_login, name='admin_login'),
    path('payment/mpesa/<str:order_number>/', views_payment.initiate_mpesa_payment, name='initiate_mpesa_payment'),
    path('payment/status/<str:order_number>/', views_payment.payment_status, name='payment_status'),
    path('mpesa/callback/', views_payment.mpesa_callback, name='mpesa_callback'),
]