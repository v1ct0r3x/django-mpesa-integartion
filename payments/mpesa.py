"""Dependency-free client for the Safaricom Daraja STK Push API."""
import base64
import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from django.conf import settings
from django.utils import timezone

class MpesaError(Exception): pass

class MpesaClient:
    SANDBOX_BASE_URL = "https://sandbox.safaricom.co.ke"
    PRODUCTION_BASE_URL = "https://api.safaricom.co.ke"
    def __init__(self): self.base_url = self.PRODUCTION_BASE_URL if settings.MPESA_ENVIRONMENT == "production" else self.SANDBOX_BASE_URL
    def _configured(self):
        values = {"MPESA_CONSUMER_KEY": settings.MPESA_CONSUMER_KEY, "MPESA_CONSUMER_SECRET": settings.MPESA_CONSUMER_SECRET, "MPESA_SHORTCODE": settings.MPESA_SHORTCODE, "MPESA_PASSKEY": settings.MPESA_PASSKEY, "MPESA_CALLBACK_URL": settings.MPESA_CALLBACK_URL}
        missing = [name for name, value in values.items() if not value]
        if missing: raise MpesaError("M-Pesa is not configured. Missing: " + ", ".join(missing))
    @staticmethod
    def _request(url, *, method="GET", headers=None, payload=None):
        body = json.dumps(payload).encode() if payload is not None else None
        try:
            with urlopen(Request(url, data=body, method=method, headers=headers or {}), timeout=30) as response: # nosec B310 configured Safaricom API
                return json.loads(response.read().decode())
        except HTTPError as error:
            raise MpesaError(f"Daraja rejected the request ({error.code}): {error.read().decode(errors='replace')}") from error
        except (URLError, TimeoutError) as error: raise MpesaError("Could not reach Daraja. Please try again shortly.") from error
    def access_token(self):
        self._configured()
        credentials = base64.b64encode(f"{settings.MPESA_CONSUMER_KEY}:{settings.MPESA_CONSUMER_SECRET}".encode()).decode()
        response = self._request(f"{self.base_url}/oauth/v1/generate?grant_type=client_credentials", headers={"Authorization": f"Basic {credentials}"})
        if "access_token" not in response: raise MpesaError("Daraja did not return an access token.")
        return response["access_token"]
    def stk_push(self, *, phone_number, amount, reference):
        token = self.access_token()
        timestamp = timezone.localtime(timezone.now()).strftime("%Y%m%d%H%M%S")
        password = base64.b64encode(f"{settings.MPESA_SHORTCODE}{settings.MPESA_PASSKEY}{timestamp}".encode()).decode()
        payload = {"BusinessShortCode": settings.MPESA_SHORTCODE, "Password": password, "Timestamp": timestamp, "TransactionType": "CustomerPayBillOnline", "Amount": amount, "PartyA": phone_number, "PartyB": settings.MPESA_SHORTCODE, "PhoneNumber": phone_number, "CallBackURL": settings.MPESA_CALLBACK_URL, "AccountReference": reference, "TransactionDesc": f"Payment {reference[:18]}"}
        response = self._request(f"{self.base_url}/mpesa/stkpush/v1/processrequest", method="POST", headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"}, payload=payload)
        if response.get("ResponseCode") != "0": raise MpesaError(response.get("errorMessage") or response.get("ResponseDescription") or "Daraja did not accept the STK request.")
        return response
