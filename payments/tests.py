import json
from unittest.mock import patch
from django.test import TestCase
from django.urls import reverse
from .models import Payment

class PaymentFlowTests(TestCase):
    @patch("payments.views.MpesaClient")
    def test_valid_form_creates_pending_payment_and_sends_push(self, client_class):
        client_class.return_value.stk_push.return_value = {"ResponseCode":"0", "CheckoutRequestID":"ws_CO_123", "MerchantRequestID":"merchant", "CustomerMessage":"Sent"}
        response = self.client.post(reverse("payments:initiate_stk_push"), {"phone_number":"0712345678", "amount":100})
        self.assertRedirects(response, reverse("payments:home"))
        payment = Payment.objects.get()
        self.assertEqual((payment.phone_number, payment.status, payment.checkout_request_id), ("254712345678", Payment.Status.PENDING, "ws_CO_123"))
    def test_callback_marks_payment_success_and_is_idempotent(self):
        payment = Payment.objects.create(phone_number="254712345678", amount=100, checkout_request_id="ws_CO_123")
        payload = {"Body":{"stkCallback":{"CheckoutRequestID":"ws_CO_123", "ResultCode":0, "ResultDesc":"Processed", "CallbackMetadata":{"Item":[{"Name":"MpesaReceiptNumber", "Value":"ABC123"}]}}}}
        url = reverse("payments:stk_callback")
        self.assertEqual(self.client.post(url, data=json.dumps(payload), content_type="application/json").status_code, 200)
        self.assertEqual(self.client.post(url, data=json.dumps(payload), content_type="application/json").status_code, 200)
        payment.refresh_from_db(); self.assertEqual((payment.status, payment.mpesa_receipt_number), (Payment.Status.SUCCESS, "ABC123"))
