from django.urls import path
from . import views
app_name = "payments"
urlpatterns = [path("", views.home, name="home"), path("pay/", views.initiate_stk_push, name="initiate_stk_push"), path("callbacks/mpesa/stk/", views.stk_callback, name="stk_callback")]
