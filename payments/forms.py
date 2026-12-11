import re
from django import forms

class StkPushForm(forms.Form):
    phone_number = forms.CharField(max_length=20, label="M-Pesa phone number")
    amount = forms.IntegerField(min_value=1, max_value=150_000, label="Amount (KES)")
    def clean_phone_number(self):
        phone = re.sub(r"[\s-]", "", self.cleaned_data["phone_number"])
        if phone.startswith("+"): phone = phone[1:]
        if phone.startswith("0"): phone = "254" + phone[1:]
        if not re.fullmatch(r"254[17]\d{8}", phone):
            raise forms.ValidationError("Enter a valid Kenyan Safaricom number, e.g. 0712345678.")
        return phone
