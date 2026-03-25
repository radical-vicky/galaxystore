from django.db import models
from django.contrib.auth.models import User
from django.db.models import Sum
from django.utils import timezone
import os

def product_image_upload_path(instance, filename):
    """Generate file path for product images"""
    ext = filename.split('.')[-1]
    timestamp = timezone.now().strftime('%Y%m%d_%H%M%S')
    return f'products/{instance.slug}_{timestamp}.{ext}'

def variant_image_upload_path(instance, filename):
    """Generate file path for variant images"""
    ext = filename.split('.')[-1]
    timestamp = timezone.now().strftime('%Y%m%d_%H%M%S')
    return f'variants/{instance.product.slug}_{instance.color}_{timestamp}.{ext}'

class Category(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)
    description = models.TextField(blank=True)
    icon = models.CharField(max_length=50, help_text="Font Awesome icon class", default="fa-star")
    image = models.ImageField(upload_to='categories/', blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name_plural = "Categories"
        ordering = ['name']
    
    def __str__(self):
        return self.name
    
    def get_product_count(self):
        return self.products.filter(is_active=True).count()

class Product(models.Model):
    CATEGORY_CHOICES = [
        ('home-appliances', 'Home Appliances'),
        ('head-earphones', 'Head & Earphones'),
        ('drinks', 'Drinks'),
        ('electronics', 'Electronics'),
        ('fashion', 'Fashion'),
    ]
    
    name = models.CharField(max_length=200)
    slug = models.SlugField(unique=True)
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name='products', null=True, blank=True)
    category_type = models.CharField(max_length=50, choices=CATEGORY_CHOICES)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    old_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    
    image = models.ImageField(upload_to=product_image_upload_path, blank=True, null=True)
    image_url = models.URLField(max_length=500, blank=True, null=True)
    
    description = models.TextField()
    specs = models.TextField(blank=True)
    features = models.TextField(blank=True)
    
    warranty = models.CharField(max_length=200, blank=True)
    weight = models.CharField(max_length=50, blank=True)
    dimensions = models.CharField(max_length=100, blank=True)
    brand = models.CharField(max_length=100, blank=True)
    model_number = models.CharField(max_length=100, blank=True)
    
    is_active = models.BooleanField(default=True)
    is_featured = models.BooleanField(default=False)
    is_on_sale = models.BooleanField(default=False)
    stock = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    average_rating = models.DecimalField(max_digits=3, decimal_places=2, default=0, help_text="Average rating from reviews")
    
    def update_rating(self):
        """Update the average rating for this product"""
        from django.db.models import Avg
        avg = self.reviews.aggregate(Avg('rating'))['rating__avg']
        self.average_rating = avg or 0
        self.save(update_fields=['average_rating'])
    
    def __str__(self):
        return self.name
    
    def get_discount_percentage(self):
        if self.old_price:
            return int(((self.old_price - self.price) / self.old_price) * 100)
        return 0
    
    def get_specs_list(self):
        if self.specs:
            return [spec.strip() for spec in self.specs.split('\n') if spec.strip()]
        return []
    
    def get_features_list(self):
        if self.features:
            return [feature.strip() for feature in self.features.split('\n') if feature.strip()]
        return []
    
    def get_image_url(self):
        if self.image and self.image.url:
            return self.image.url
        return self.image_url or ''

class ProductVariant(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='variants')
    color = models.CharField(max_length=50)
    color_name = models.CharField(max_length=100)
    image = models.ImageField(upload_to=variant_image_upload_path, blank=True, null=True)
    image_url = models.URLField(max_length=500, blank=True, null=True)
    stock = models.PositiveIntegerField(default=0)
    price_adjustment = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    
    def __str__(self):
        return f"{self.product.name} - {self.color_name}"
    
    def get_image_url(self):
        if self.image and self.image.url:
            return self.image.url
        return self.image_url or ''
    
    def get_price(self):
        return self.product.price + self.price_adjustment

class Cart(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True)
    session_key = models.CharField(max_length=40, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['user'], condition=models.Q(user__isnull=False), name='unique_user_cart'),
            models.UniqueConstraint(fields=['session_key'], condition=models.Q(session_key__isnull=False), name='unique_session_cart'),
        ]
    
    def get_total(self):
        total = 0
        for item in self.items.select_related('product', 'variant'):
            if item.variant:
                price = item.product.price + item.variant.price_adjustment
            else:
                price = item.product.price
            total += price * item.quantity
        return total
    
    def get_total_items(self):
        total = self.items.aggregate(total=Sum('quantity'))['total']
        return total or 0

class CartItem(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    variant = models.ForeignKey(ProductVariant, on_delete=models.CASCADE, null=True, blank=True)
    quantity = models.PositiveIntegerField(default=1)
    
    class Meta:
        constraints = [models.UniqueConstraint(fields=['cart', 'product', 'variant'], name='unique_cart_item')]
    
    @property
    def price(self):
        if self.variant:
            return self.product.price + self.variant.price_adjustment
        return self.product.price
    
    @property
    def total_price(self):
        return self.price * self.quantity
    
    def __str__(self):
        variant_text = f" ({self.variant.color_name})" if self.variant else ""
        return f"{self.product.name}{variant_text} x {self.quantity}"

# ============== TRACKING MODELS ==============

class Courier(models.Model):
    """Shipping courier companies"""
    COURIER_TYPES = [
        ('local', 'Local Courier'),
        ('international', 'International'),
        ('express', 'Express Delivery'),
    ]
    
    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)
    code = models.CharField(max_length=20, unique=True, help_text="Courier code for API integration")
    type = models.CharField(max_length=20, choices=COURIER_TYPES, default='local')
    website = models.URLField(blank=True)
    tracking_url = models.URLField(blank=True, help_text="URL template for tracking (use {tracking_number})")
    phone = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    logo = models.ImageField(upload_to='couriers/', blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['name']
    
    def __str__(self):
        return self.name
    
    def get_tracking_url(self, tracking_number):
        if self.tracking_url and tracking_number:
            return self.tracking_url.format(tracking_number=tracking_number)
        return None

class Shipment(models.Model):
    """Shipment tracking information for orders"""
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('picked_up', 'Picked Up'),
        ('in_transit', 'In Transit'),
        ('out_for_delivery', 'Out for Delivery'),
        ('delivered', 'Delivered'),
        ('failed', 'Delivery Failed'),
        ('returned', 'Returned to Sender'),
        ('cancelled', 'Cancelled'),
    ]
    
    order = models.OneToOneField('Order', on_delete=models.CASCADE, related_name='shipment')
    courier = models.ForeignKey(Courier, on_delete=models.SET_NULL, null=True, blank=True)
    tracking_number = models.CharField(max_length=100, blank=True, unique=True, null=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    estimated_delivery = models.DateField(null=True, blank=True)
    actual_delivery = models.DateField(null=True, blank=True)
    weight = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    dimensions = models.CharField(max_length=100, blank=True)
    shipping_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"Shipment for Order {self.order.order_number}"
    
    def get_progress_percentage(self):
        progress_map = {
            'pending': 10, 'processing': 20, 'picked_up': 40,
            'in_transit': 60, 'out_for_delivery': 80, 'delivered': 100,
            'failed': 0, 'returned': 0, 'cancelled': 0,
        }
        return progress_map.get(self.status, 0)

class ShipmentTracking(models.Model):
    """Individual tracking events for a shipment"""
    EVENT_TYPES = [
        ('created', 'Shipment Created'),
        ('picked_up', 'Picked Up'),
        ('processed', 'Processed at Facility'),
        ('departed', 'Departed Facility'),
        ('arrived', 'Arrived at Facility'),
        ('out_for_delivery', 'Out for Delivery'),
        ('delivered', 'Delivered'),
        ('exception', 'Exception'),
        ('returned', 'Returned'),
    ]
    
    shipment = models.ForeignKey(Shipment, on_delete=models.CASCADE, related_name='tracking_events')
    event_type = models.CharField(max_length=20, choices=EVENT_TYPES)
    location = models.CharField(max_length=200, blank=True)
    description = models.TextField()
    event_date = models.DateTimeField(default=timezone.now)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-event_date']
        verbose_name_plural = "Shipment Tracking Events"
    
    def __str__(self):
        return f"{self.get_event_type_display()} - {self.event_date.strftime('%Y-%m-%d %H:%M')}"
    
    def get_icon(self):
        icons = {
            'created': 'fa-box', 'picked_up': 'fa-truck', 'processed': 'fa-warehouse',
            'departed': 'fa-truck-moving', 'arrived': 'fa-map-marker-alt',
            'out_for_delivery': 'fa-truck', 'delivered': 'fa-check-circle',
            'exception': 'fa-exclamation-triangle', 'returned': 'fa-undo-alt',
        }
        return icons.get(self.event_type, 'fa-info-circle')
class Order(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('shipped', 'Shipped'),
        ('delivered', 'Delivered'),
        ('cancelled', 'Cancelled'),
    ]
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True)
    order_number = models.CharField(max_length=20, unique=True)
    full_name = models.CharField(max_length=200)
    email = models.EmailField()
    phone = models.CharField(max_length=15)
    address = models.TextField()
    city = models.CharField(max_length=100)
    notes = models.TextField(blank=True)
    total = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    
    # Add these fields if not present
    estimated_delivery_date = models.DateField(null=True, blank=True)
    actual_delivery_date = models.DateField(null=True, blank=True)
    tracking_number = models.CharField(max_length=100, blank=True, null=True)
    courier_name = models.CharField(max_length=100, blank=True)
    courier_tracking_url = models.URLField(blank=True, null=True)
    delivery_notes = models.TextField(blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"Order {self.order_number}"
    
    def get_delivery_status_display(self):
        status_map = {
            'pending': 'Order Received',
            'processing': 'Processing',
            'shipped': 'Shipped',
            'delivered': 'Delivered',
            'cancelled': 'Cancelled',
        }
        return status_map.get(self.status, self.status)
    
    def get_delivery_progress(self):
        progress_map = {
            'pending': 10,
            'processing': 25,
            'shipped': 60,
            'delivered': 100,
            'cancelled': 0,
        }
        return progress_map.get(self.status, 0)

class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    variant = models.ForeignKey(ProductVariant, on_delete=models.CASCADE, null=True, blank=True)
    quantity = models.PositiveIntegerField()
    price = models.DecimalField(max_digits=10, decimal_places=2)
    
    @property
    def total_price(self):
        return self.price * self.quantity

class ProductReview(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reviews')
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='reviews')
    rating = models.PositiveSmallIntegerField(choices=[(i, i) for i in range(1, 6)])
    comment = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        unique_together = ['user', 'product']
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.user.username} - {self.product.name} - {self.rating} stars"

class ContactMessage(models.Model):
    DEPARTMENT_CHOICES = [
        ('sales', 'Sales'),
        ('support', 'Technical Support'),
        ('billing', 'Billing'),
        ('general', 'General Inquiry'),
    ]
    
    name = models.CharField(max_length=200)
    email = models.EmailField()
    subject = models.CharField(max_length=200)
    department = models.CharField(max_length=50, choices=DEPARTMENT_CHOICES, default='general')
    message = models.TextField()
    is_replied = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"Message from {self.name} - {self.subject}"

class NewsletterSubscriber(models.Model):
    email = models.EmailField(unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return self.email

class Wishlist(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='wishlist')
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ['user', 'product']
    
    def __str__(self):
        return f"{self.user.username} - {self.product.name}"

def get_or_create_cart(request):
    """Get or create cart for the current user/session"""
    if request.user.is_authenticated:
        cart, created = Cart.objects.get_or_create(user=request.user)
        if request.session.session_key:
            session_key = request.session.session_key
            try:
                anonymous_cart = Cart.objects.get(session_key=session_key)
                for item in anonymous_cart.items.all():
                    cart_item, item_created = CartItem.objects.get_or_create(
                        cart=cart,
                        product=item.product,
                        variant=item.variant,
                        defaults={'quantity': item.quantity}
                    )
                    if not item_created:
                        cart_item.quantity += item.quantity
                        cart_item.save()
                anonymous_cart.delete()
            except Cart.DoesNotExist:
                pass
    else:
        session_key = request.session.session_key
        if not session_key:
            request.session.create()
            session_key = request.session.session_key
        cart, created = Cart.objects.get_or_create(session_key=session_key)
    
    return cart


# Add these models to your existing models.py

class Payment(models.Model):
    PAYMENT_STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('cancelled', 'Cancelled'),
    ]
    
    PAYMENT_METHOD_CHOICES = [
        ('mpesa', 'M-Pesa'),
        ('card', 'Credit Card'),
        ('bank', 'Bank Transfer'),
    ]
    
    order = models.OneToOneField('Order', on_delete=models.CASCADE, related_name='payment')
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHOD_CHOICES)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=20, choices=PAYMENT_STATUS_CHOICES, default='pending')
    transaction_id = models.CharField(max_length=100, blank=True, null=True)
    checkout_request_id = models.CharField(max_length=100, blank=True, null=True)
    merchant_request_id = models.CharField(max_length=100, blank=True, null=True)
    mpesa_receipt_number = models.CharField(max_length=50, blank=True, null=True)
    phone_number = models.CharField(max_length=15, blank=True)
    result_code = models.IntegerField(null=True, blank=True)
    result_desc = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"Payment for Order {self.order.order_number} - {self.get_status_display()}"
    
    def mark_completed(self, receipt_number, transaction_id=None):
        self.status = 'completed'
        self.mpesa_receipt_number = receipt_number
        if transaction_id:
            self.transaction_id = transaction_id
        self.save()
        # Update order status
        self.order.status = 'processing'
        self.order.save()
    
    def mark_failed(self, result_desc):
        self.status = 'failed'
        self.result_desc = result_desc
        self.save()

class MpesaCallback(models.Model):
    """Store M-Pesa callback responses"""
    payment = models.ForeignKey(Payment, on_delete=models.CASCADE, related_name='callbacks', null=True, blank=True)
    checkout_request_id = models.CharField(max_length=100)
    merchant_request_id = models.CharField(max_length=100, blank=True)
    result_code = models.IntegerField()
    result_desc = models.TextField()
    callback_data = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"Callback for {self.checkout_request_id} - Code {self.result_code}"