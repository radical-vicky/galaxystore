import json
import uuid
from django.shortcuts import render, get_object_or_404, redirect
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import csrf_exempt
from django.contrib import messages
from django.utils import timezone
from .models import Order, Payment, MpesaCallback
from .mpesa import mpesa_client

@login_required
def initiate_mpesa_payment(request, order_number):
    """Initiate M-Pesa payment for an order"""
    order = get_object_or_404(Order, order_number=order_number, user=request.user)
    
    # Check if order already has a payment
    if hasattr(order, 'payment'):
        if order.payment.status == 'completed':
            messages.error(request, 'This order has already been paid.')
            return redirect('order_detail', order_number=order.order_number)
    
    if request.method == 'POST':
        phone_number = request.POST.get('phone_number')
        
        if not phone_number:
            messages.error(request, 'Please enter your M-Pesa phone number.')
            return redirect('initiate_mpesa_payment', order_number=order.order_number)
        
        # Create payment record
        payment = Payment.objects.create(
            order=order,
            payment_method='mpesa',
            amount=order.total,
            phone_number=phone_number,
            status='pending'
        )
        
        # Initiate STK Push
        response = mpesa_client.stk_push(
            phone_number=phone_number,
            amount=float(order.total),
            account_reference=f'Order{order.order_number}',
            transaction_desc=f'Payment for Order {order.order_number}'
        )
        
        if response.get('success'):
            payment.checkout_request_id = response.get('checkout_request_id')
            payment.merchant_request_id = response.get('merchant_request_id')
            payment.status = 'processing'
            payment.save()
            
            # Store in session for checking
            request.session['checkout_request_id'] = response.get('checkout_request_id')
            
            messages.success(request, 'Please check your phone to complete the payment.')
            return redirect('payment_status', order_number=order.order_number)
        else:
            payment.status = 'failed'
            payment.result_desc = response.get('error', 'Payment initiation failed')
            payment.save()
            messages.error(request, f'Payment initiation failed: {response.get("error", "Unknown error")}')
            return redirect('initiate_mpesa_payment', order_number=order.order_number)
    
    context = {
        'order': order
    }
    return render(request, 'frontend/mpesa_payment.html', context)

@login_required
def payment_status(request, order_number):
    """Check payment status"""
    order = get_object_or_404(Order, order_number=order_number, user=request.user)
    payment = getattr(order, 'payment', None)
    
    if not payment:
        return redirect('initiate_mpesa_payment', order_number=order.order_number)
    
    # Check status if still processing
    if payment.status == 'processing' and payment.checkout_request_id:
        status_response = mpesa_client.check_transaction_status(payment.checkout_request_id)
        
        if status_response.get('ResultCode') == 0:
            payment.mark_completed(
                receipt_number=status_response.get('ReceiptNumber', ''),
                transaction_id=status_response.get('TransactionID')
            )
        elif status_response.get('ResultCode') is not None:
            payment.mark_failed(status_response.get('ResultDesc', 'Payment failed'))
    
    context = {
        'order': order,
        'payment': payment
    }
    return render(request, 'frontend/payment_status.html', context)

@csrf_exempt
def mpesa_callback(request):
    """M-Pesa STK Push Callback URL"""
    if request.method == 'POST':
        try:
            callback_data = json.loads(request.body)
            
            # Extract data
            body = callback_data.get('Body', {})
            stk_callback = body.get('stkCallback', {})
            
            result_code = stk_callback.get('ResultCode')
            result_desc = stk_callback.get('ResultDesc')
            checkout_request_id = stk_callback.get('CheckoutRequestID')
            merchant_request_id = stk_callback.get('MerchantRequestID')
            
            # Find payment record
            payment = Payment.objects.filter(checkout_request_id=checkout_request_id).first()
            
            # Store callback
            MpesaCallback.objects.create(
                payment=payment,
                checkout_request_id=checkout_request_id,
                merchant_request_id=merchant_request_id,
                result_code=result_code,
                result_desc=result_desc,
                callback_data=callback_data
            )
            
            if payment:
                if result_code == 0:  # Success
                    # Get callback metadata
                    callback_metadata = stk_callback.get('CallbackMetadata', {})
                    items = callback_metadata.get('Item', [])
                    
                    receipt_number = None
                    transaction_id = None
                    
                    for item in items:
                        if item.get('Name') == 'MpesaReceiptNumber':
                            receipt_number = item.get('Value')
                        elif item.get('Name') == 'TransactionID':
                            transaction_id = item.get('Value')
                    
                    payment.mark_completed(receipt_number, transaction_id)
                else:
                    payment.mark_failed(result_desc)
            
            return JsonResponse({'ResultCode': 0, 'ResultDesc': 'Success'})
        except Exception as e:
            print(f"Callback error: {e}")
            return JsonResponse({'ResultCode': 1, 'ResultDesc': 'Failed'})
    
    return JsonResponse({'ResultCode': 1, 'ResultDesc': 'Method not allowed'})

@login_required
def simulate_payment(request, order_number):
    """Simulate payment for testing (development only)"""
    if not settings.DEBUG:
        return JsonResponse({'error': 'Only available in development'}, status=404)
    
    order = get_object_or_404(Order, order_number=order_number, user=request.user)
    
    if request.method == 'POST':
        payment, created = Payment.objects.get_or_create(
            order=order,
            defaults={
                'payment_method': 'mpesa',
                'amount': order.total,
                'status': 'pending'
            }
        )
        
        payment.mark_completed(
            receipt_number=f'SIM{order.order_number}',
            transaction_id=f'TX{order.order_number}'
        )
        
        messages.success(request, 'Payment simulated successfully!')
        return redirect('order_success', order_number=order.order_number)
    
    return render(request, 'frontend/simulate_payment.html', {'order': order})