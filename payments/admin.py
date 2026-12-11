from django.contrib import admin
from .models import Payment

@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("reference", "phone_number", "amount", "status", "mpesa_receipt_number", "created_at")
    list_filter = ("status", "created_at")
    search_fields = ("reference", "phone_number", "checkout_request_id", "mpesa_receipt_number")
    readonly_fields = ("reference", "created_at", "updated_at")
