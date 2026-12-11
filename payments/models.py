import uuid
from django.db import models

class Payment(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        SUCCESS = "SUCCESS", "Successful"
        FAILED = "FAILED", "Failed or cancelled"
    reference = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    phone_number = models.CharField(max_length=12)
    amount = models.PositiveIntegerField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    checkout_request_id = models.CharField(max_length=128, blank=True, unique=True, null=True)
    merchant_request_id = models.CharField(max_length=128, blank=True)
    mpesa_receipt_number = models.CharField(max_length=64, blank=True)
    result_code = models.IntegerField(blank=True, null=True)
    result_description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta: ordering = ["-created_at"]
    def __str__(self): return f"{self.reference} — KES {self.amount} ({self.status})"
