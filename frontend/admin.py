from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse
from django.db.models import Sum, Avg
from django.utils import timezone
from .models import (
    Category, Product, ProductVariant, Cart, CartItem,
    Order, OrderItem, ContactMessage, NewsletterSubscriber, Wishlist,
    ProductReview, Courier, Shipment, ShipmentTracking,
    Payment, MpesaCallback  # Add these new models
)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'slug', 'icon', 'image_preview', 'get_product_count', 'created_at']
    list_filter = ['created_at']
    search_fields = ['name', 'description']
    prepopulated_fields = {'slug': ('name',)}
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('name', 'slug', 'description')
        }),
        ('Display Settings', {
            'fields': ('icon', 'image'),
            'description': 'Icon: Font Awesome class (e.g., fa-star, fa-mobile-alt). Image: Upload category image.'
        }),
        ('Timestamps', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        }),
    )
    readonly_fields = ['created_at']
    
    def image_preview(self, obj):
        if obj.image and obj.image.url:
            return format_html('<img src="{}" style="max-height: 50px; max-width: 50px; border-radius: 8px;" />', obj.image.url)
        return 'No Image'
    image_preview.short_description = 'Image'
    
    def get_product_count(self, obj):
        count = obj.products.filter(is_active=True).count()
        url = reverse('admin:frontend_product_changelist') + f'?category__id__exact={obj.id}'
        return format_html('<a href="{}">{} products</a>', url, count)
    get_product_count.short_description = 'Products'


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = [
        'name', 'category', 'price_display', 'old_price_display', 
        'stock', 'is_active', 'is_featured', 'is_on_sale', 'image_preview', 'avg_rating'
    ]
    list_filter = ['category', 'category_type', 'is_active', 'is_featured', 'is_on_sale', 'created_at']
    search_fields = ['name', 'description', 'slug', 'brand', 'model_number']
    prepopulated_fields = {'slug': ('name',)}
    list_editable = ['stock', 'is_active', 'is_featured', 'is_on_sale']
    list_per_page = 50
    date_hierarchy = 'created_at'
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('name', 'slug', 'category', 'category_type', 'brand', 'model_number', 'description')
        }),
        ('Pricing', {
            'fields': ('price', 'old_price'),
            'classes': ('wide',)
        }),
        ('Inventory', {
            'fields': ('stock', 'is_active'),
        }),
        ('Images', {
            'fields': ('image', 'image_url'),
            'description': 'Upload an image file OR provide a URL. Uploaded image takes priority.'
        }),
        ('Specifications (One per line)', {
            'fields': ('specs', 'features', 'warranty', 'weight', 'dimensions'),
            'description': 'Enter each specification or feature on a new line. Leave blank if not applicable.'
        }),
        ('Display Settings', {
            'fields': ('is_featured', 'is_on_sale'),
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    readonly_fields = ['created_at', 'updated_at']
    
    def price_display(self, obj):
        return format_html('<strong style="color: #28a745;">Ksh {}</strong>', obj.price)
    price_display.short_description = 'Price'
    
    def old_price_display(self, obj):
        if obj.old_price:
            return format_html('<span style="text-decoration: line-through; color: #dc3545;">Ksh {}</span>', obj.old_price)
        return '-'
    old_price_display.short_description = 'Old Price'
    
    def image_preview(self, obj):
        img_url = obj.get_image_url()
        if img_url:
            return format_html('<img src="{}" style="max-height: 50px; max-width: 50px; object-fit: cover; border-radius: 8px;" />', img_url)
        return 'No Image'
    image_preview.short_description = 'Image'
    
    def avg_rating(self, obj):
        avg = obj.reviews.aggregate(avg=Avg('rating'))['avg']
        if avg:
            stars = '★' * int(round(avg)) + '☆' * (5 - int(round(avg)))
            return format_html('<span title="{} out of 5 stars" style="color: #f39c12;">{}</span>', round(avg, 1), stars)
        return 'No reviews'
    avg_rating.short_description = 'Rating'
    
    def save_model(self, request, obj, form, change):
        if obj.old_price and obj.old_price > obj.price:
            obj.is_on_sale = True
        else:
            obj.is_on_sale = False
        super().save_model(request, obj, form, change)
    
    actions = ['make_active', 'make_inactive', 'make_featured', 'make_unfeatured', 'clear_sale']


@admin.register(ProductVariant)
class ProductVariantAdmin(admin.ModelAdmin):
    list_display = ['product', 'color_name', 'color', 'image_preview', 'stock', 'price_adjustment']
    list_filter = ['product', 'color']
    search_fields = ['product__name', 'color_name']
    list_editable = ['stock', 'price_adjustment']
    
    def image_preview(self, obj):
        img_url = obj.get_image_url()
        if img_url:
            return format_html('<img src="{}" style="max-height: 40px; max-width: 40px; border-radius: 8px;" />', img_url)
        return '-'
    image_preview.short_description = 'Image'


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ['order_link', 'amount_display', 'payment_method', 'status_badge', 'transaction_id', 'created_at']
    list_filter = ['status', 'payment_method', 'created_at']
    search_fields = ['order__order_number', 'transaction_id', 'mpesa_receipt_number', 'phone_number']
    readonly_fields = ['created_at', 'updated_at']
    list_per_page = 50
    date_hierarchy = 'created_at'
    
    fieldsets = (
        ('Order Information', {
            'fields': ('order', 'payment_method', 'amount')
        }),
        ('Payment Status', {
            'fields': ('status', 'result_code', 'result_desc')
        }),
        ('Transaction Details', {
            'fields': ('transaction_id', 'checkout_request_id', 'merchant_request_id', 'mpesa_receipt_number', 'phone_number')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def order_link(self, obj):
        url = reverse('admin:frontend_order_change', args=[obj.order.id])
        return format_html('<a href="{}">Order {}</a>', url, obj.order.order_number)
    order_link.short_description = 'Order'
    
    def amount_display(self, obj):
        return format_html('<strong style="color: #28a745;">Ksh {}</strong>', obj.amount)
    amount_display.short_description = 'Amount'
    
    def status_badge(self, obj):
        colors = {
            'completed': '#28a745',
            'processing': '#ffc107',
            'pending': '#6c757d',
            'failed': '#dc3545',
            'cancelled': '#dc3545',
        }
        color = colors.get(obj.status, '#6c757d')
        return format_html(
            '<span style="color: {}; font-weight: bold;">{}</span>',
            color,
            obj.get_status_display()
        )
    status_badge.short_description = 'Status'
    
    actions = ['mark_as_completed', 'mark_as_failed']
    
    def mark_as_completed(self, request, queryset):
        updated = queryset.update(status='completed')
        self.message_user(request, f'{updated} payments marked as completed.')
    mark_as_completed.short_description = "Mark selected payments as completed"
    
    def mark_as_failed(self, request, queryset):
        updated = queryset.update(status='failed')
        self.message_user(request, f'{updated} payments marked as failed.')
    mark_as_failed.short_description = "Mark selected payments as failed"


@admin.register(MpesaCallback)
class MpesaCallbackAdmin(admin.ModelAdmin):
    list_display = ['payment', 'checkout_request_id', 'result_code', 'result_desc', 'created_at']
    list_filter = ['result_code', 'created_at']
    search_fields = ['checkout_request_id', 'merchant_request_id', 'result_desc']
    readonly_fields = ['created_at', 'callback_data']
    list_per_page = 50
    
    fieldsets = (
        ('Callback Information', {
            'fields': ('payment', 'checkout_request_id', 'merchant_request_id')
        }),
        ('Result', {
            'fields': ('result_code', 'result_desc')
        }),
        ('Data', {
            'fields': ('callback_data',),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        }),
    )
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('payment')


@admin.register(Courier)
class CourierAdmin(admin.ModelAdmin):
    list_display = ['name', 'code', 'type', 'logo_preview', 'is_active', 'created_at']
    list_filter = ['type', 'is_active', 'created_at']
    search_fields = ['name', 'code', 'email', 'phone']
    prepopulated_fields = {'slug': ('name',)}
    list_editable = ['is_active']
    
    def logo_preview(self, obj):
        if obj.logo and obj.logo.url:
            return format_html('<img src="{}" style="max-height: 40px; max-width: 40px; border-radius: 4px;" />', obj.logo.url)
        return '-'
    logo_preview.short_description = 'Logo'


@admin.register(Shipment)
class ShipmentAdmin(admin.ModelAdmin):
    list_display = ['order_link', 'tracking_number', 'courier', 'status_badge', 'progress_percentage', 'estimated_delivery']
    list_filter = ['status', 'courier', 'created_at']
    search_fields = ['order__order_number', 'tracking_number']
    readonly_fields = ['created_at', 'updated_at']
    date_hierarchy = 'created_at'
    
    fieldsets = (
        ('Order Information', {
            'fields': ('order', 'courier', 'tracking_number')
        }),
        ('Status', {
            'fields': ('status', 'estimated_delivery', 'actual_delivery')
        }),
        ('Shipping Details', {
            'fields': ('weight', 'dimensions', 'shipping_cost', 'notes')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def order_link(self, obj):
        url = reverse('admin:frontend_order_change', args=[obj.order.id])
        return format_html('<a href="{}">Order {}</a>', url, obj.order.order_number)
    order_link.short_description = 'Order'
    
    def status_badge(self, obj):
        colors = {
            'pending': '#f39c12',
            'processing': '#3498db',
            'picked_up': '#9b59b6',
            'in_transit': '#3498db',
            'out_for_delivery': '#e67e22',
            'delivered': '#27ae60',
            'failed': '#e74c3c',
            'returned': '#95a5a6',
            'cancelled': '#7f8c8d',
        }
        color = colors.get(obj.status, '#95a5a6')
        return format_html(
            '<span style="color: {}; font-weight: bold;">{}</span>',
            color,
            obj.get_status_display()
        )
    status_badge.short_description = 'Status'
    
    def progress_percentage(self, obj):
        percentage = obj.get_progress_percentage()
        return format_html(
            '<div style="width: 100px; background: #eee; border-radius: 10px; overflow: hidden;">'
            '<div style="width: {}%; background: #27ae60; color: white; text-align: center; font-size: 10px; padding: 2px;">{}%</div>'
            '</div>',
            percentage, percentage
        )
    progress_percentage.short_description = 'Progress'


@admin.register(ShipmentTracking)
class ShipmentTrackingAdmin(admin.ModelAdmin):
    list_display = ['shipment', 'event_type', 'location', 'event_date', 'created_at']
    list_filter = ['event_type', 'event_date']
    search_fields = ['shipment__order__order_number', 'description', 'location']
    date_hierarchy = 'event_date'
    
    fieldsets = (
        ('Shipment Information', {
            'fields': ('shipment', 'event_type')
        }),
        ('Event Details', {
            'fields': ('location', 'description', 'event_date')
        }),
        ('Timestamps', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        }),
    )


@admin.register(ProductReview)
class ProductReviewAdmin(admin.ModelAdmin):
    list_display = ['user', 'product', 'rating_stars', 'comment_preview', 'created_at']
    list_filter = ['rating', 'created_at', 'product']
    search_fields = ['user__username', 'user__email', 'product__name', 'comment']
    readonly_fields = ['created_at', 'updated_at']
    
    def rating_stars(self, obj):
        stars = '★' * obj.rating + '☆' * (5 - obj.rating)
        return format_html('<span style="color: #f39c12; font-size: 16px;">{}</span>', stars)
    rating_stars.short_description = 'Rating'
    
    def comment_preview(self, obj):
        if len(obj.comment) > 50:
            return obj.comment[:50] + '...'
        return obj.comment
    comment_preview.short_description = 'Comment'

@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ['id', 'user_info', 'session_key_short', 'item_count', 'total_value', 'created_at']
    list_filter = ['created_at']
    search_fields = ['user__username', 'user__email', 'session_key']
    readonly_fields = ['created_at', 'updated_at']
    
    fieldsets = (
        ('Cart Information', {
            'fields': ('user', 'session_key')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def user_info(self, obj):
        if obj.user:
            return format_html('<a href="{}">{}</a>', 
                reverse('admin:auth_user_change', args=[obj.user.id]), 
                obj.user.username)
        return 'Anonymous'
    user_info.short_description = 'User'
    
    def session_key_short(self, obj):
        if obj.session_key:
            return obj.session_key[:20] + '...' if len(obj.session_key) > 20 else obj.session_key
        return '-'
    session_key_short.short_description = 'Session Key'
    
    def item_count(self, obj):
        count = obj.items.aggregate(total=Sum('quantity'))['total'] or 0
        return format_html('<strong>{}</strong> items', count)
    item_count.short_description = 'Items'
    
    def total_value(self, obj):
        total = obj.get_total()
        return format_html('<strong style="color: #28a745;">Ksh {}</strong>', total)
    total_value.short_description = 'Total'

@admin.register(CartItem)
class CartItemAdmin(admin.ModelAdmin):
    list_display = ['cart', 'product', 'variant', 'quantity', 'total_price']
    list_filter = ['cart', 'product']
    search_fields = ['product__name', 'cart__user__username']
    
    def total_price(self, obj):
        total = obj.quantity * obj.product.price
        return format_html('Ksh {}', total)
    total_price.short_description = 'Total'
@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = [
        'order_number', 'user', 'full_name', 'phone', 
        'total', 'status', 'get_payment_status', 
        'estimated_delivery_date', 'tracking_number', 'created_at'
    ]
    list_filter = ['status', 'created_at', 'city', 'estimated_delivery_date']
    search_fields = ['order_number', 'full_name', 'email', 'phone', 'tracking_number']
    list_editable = ['status', 'estimated_delivery_date', 'tracking_number']  # Removed courier_name
    list_per_page = 50
    date_hierarchy = 'created_at'
    
    fieldsets = (
        ('Order Information', {
            'fields': ('order_number', 'user', 'status')
        }),
        ('Customer Details', {
            'fields': ('full_name', 'email', 'phone', 'address', 'city')
        }),
        ('Delivery Tracking', {
            'fields': ('estimated_delivery_date', 'actual_delivery_date', 'tracking_number', 'courier_name', 'courier_tracking_url', 'delivery_notes'),
            'description': 'Update delivery information for customer tracking'
        }),
        ('Order Summary', {
            'fields': ('total', 'notes')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    readonly_fields = ['order_number', 'created_at', 'updated_at']
    
    def get_payment_status(self, obj):
        """Get payment status for the order"""
        if hasattr(obj, 'payment'):
            payment = obj.payment
            colors = {
                'completed': '#28a745',
                'processing': '#ffc107',
                'pending': '#6c757d',
                'failed': '#dc3545',
            }
            color = colors.get(payment.status, '#6c757d')
            return format_html(
                '<span style="color: {}; font-weight: bold;">{}</span>',
                color,
                payment.get_status_display()
            )
        return 'Pending'
    get_payment_status.short_description = 'Payment Status'
    
    def tracking_link(self, obj):
        if obj.tracking_number:
            return format_html(
                '<a href="{}" target="_blank">{}</a>' if obj.courier_tracking_url else '{}',
                obj.courier_tracking_url or '#',
                obj.tracking_number
            )
        return '-'
    tracking_link.short_description = 'Tracking'
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('payment')
    
    actions = ['mark_as_processing', 'mark_as_shipped', 'mark_as_delivered', 'mark_as_cancelled', 'set_estimated_delivery']
    
    def mark_as_processing(self, request, queryset):
        updated = queryset.update(status='processing')
        self.message_user(request, f'{updated} orders marked as processing.')
    mark_as_processing.short_description = "Mark selected orders as processing"
    
    def mark_as_shipped(self, request, queryset):
        updated = queryset.update(status='shipped')
        self.message_user(request, f'{updated} orders marked as shipped.')
    mark_as_shipped.short_description = "Mark selected orders as shipped"
    
    def mark_as_delivered(self, request, queryset):
        updated = queryset.update(status='delivered', actual_delivery_date=timezone.now().date())
        self.message_user(request, f'{updated} orders marked as delivered.')
    mark_as_delivered.short_description = "Mark selected orders as delivered"
    
    def mark_as_cancelled(self, request, queryset):
        updated = queryset.update(status='cancelled')
        self.message_user(request, f'{updated} orders cancelled.')
    mark_as_cancelled.short_description = "Cancel selected orders"
    
    def set_estimated_delivery(self, request, queryset):
        """Set estimated delivery date to 7 days from now"""
        import datetime
        delivery_date = timezone.now().date() + datetime.timedelta(days=7)
        updated = queryset.update(estimated_delivery_date=delivery_date)
        self.message_user(request, f'Estimated delivery date set for {updated} orders.')
    set_estimated_delivery.short_description = "Set estimated delivery (7 days)"
@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ['order', 'product', 'variant', 'quantity', 'price_display', 'total_display']
    list_filter = ['order__status', 'product']
    search_fields = ['order__order_number', 'product__name']
    readonly_fields = ['order', 'product', 'variant', 'quantity', 'price']
    
    def price_display(self, obj):
        return format_html('Ksh {}', obj.price)
    price_display.short_description = 'Unit Price'
    
    def total_display(self, obj):
        total = obj.quantity * obj.price
        return format_html('Ksh {}', total)
    total_display.short_description = 'Total'


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ['name', 'email', 'subject', 'department', 'is_replied', 'created_at']
    list_filter = ['department', 'is_replied', 'created_at']
    search_fields = ['name', 'email', 'subject', 'message']
    list_editable = ['is_replied']
    readonly_fields = ['created_at']


@admin.register(NewsletterSubscriber)
class NewsletterSubscriberAdmin(admin.ModelAdmin):
    list_display = ['email', 'created_at']
    list_filter = ['created_at']
    search_fields = ['email']
    readonly_fields = ['created_at']
    
    def has_add_permission(self, request):
        return False


@admin.register(Wishlist)
class WishlistAdmin(admin.ModelAdmin):
    list_display = ['user', 'product', 'created_at']
    list_filter = ['created_at']
    search_fields = ['user__username', 'product__name']
    readonly_fields = ['created_at']


# Custom admin site header
admin.site.site_header = 'Galaxy Store Administration'
admin.site.site_title = 'Galaxy Store Admin'
admin.site.index_title = 'Welcome to Galaxy Store Management Portal'