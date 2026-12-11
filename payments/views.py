import json
from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from .forms import StkPushForm
from .models import Payment
from .mpesa import MpesaClient, MpesaError

def home(request): return render(request, "payments/home.html", {"form": StkPushForm()})

@require_POST
def initiate_stk_push(request):
    form = StkPushForm(request.POST)
    if not form.is_valid(): return render(request, "payments/home.html", {"form": form}, status=400)
    payment = Payment.objects.create(phone_number=form.cleaned_data["phone_number"], amount=form.cleaned_data["amount"])
    try:
        response = MpesaClient().stk_push(phone_number=payment.phone_number, amount=payment.amount, reference=str(payment.reference))
    except MpesaError as error:
        payment.status, payment.result_description = Payment.Status.FAILED, str(error)
        payment.save(update_fields=["status", "result_description", "updated_at"])
        messages.error(request, str(error)); return redirect("payments:home")
    payment.checkout_request_id = response.get("CheckoutRequestID", "") or None
    payment.merchant_request_id = response.get("MerchantRequestID", "")
    payment.result_description = response.get("CustomerMessage", "STK prompt sent.")
    payment.save(update_fields=["checkout_request_id", "merchant_request_id", "result_description", "updated_at"])
    messages.success(request, "STK prompt sent. Check your phone and enter your M-Pesa PIN to complete the payment.")
    return redirect("payments:home")

@csrf_exempt
@require_POST
def stk_callback(request):
    """Record a Daraja result; safe when Daraja retries a callback."""
    try: callback = json.loads(request.body).get("Body", {}).get("stkCallback", {})
    except (UnicodeDecodeError, json.JSONDecodeError): return JsonResponse({"ResultCode": 1, "ResultDesc": "Invalid JSON"}, status=400)
    checkout_id = callback.get("CheckoutRequestID")
    if not checkout_id: return JsonResponse({"ResultCode": 1, "ResultDesc": "Missing CheckoutRequestID"}, status=400)
    try: payment = Payment.objects.get(checkout_request_id=checkout_id)
    except Payment.DoesNotExist: return JsonResponse({"ResultCode": 0, "ResultDesc": "Accepted"})
    result_code = int(callback.get("ResultCode", 1))
    payment.result_code, payment.result_description = result_code, callback.get("ResultDesc", "")
    if result_code == 0:
        payment.status = Payment.Status.SUCCESS
        for item in callback.get("CallbackMetadata", {}).get("Item", []):
            if item.get("Name") == "MpesaReceiptNumber": payment.mpesa_receipt_number = str(item.get("Value", "")); break
    else: payment.status = Payment.Status.FAILED
    payment.save()
    return JsonResponse({"ResultCode": 0, "ResultDesc": "Accepted"})
