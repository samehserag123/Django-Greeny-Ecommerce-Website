from django.urls import path

from . import views

app_name = 'sales'

urlpatterns = [
    path('', views.till, name='till'),
    path('search', views.search, name='search'),
    path('sell', views.sell, name='sell'),
    path('invoices/', views.sale_list, name='list'),
    path('invoices/<int:pk>', views.invoice, name='invoice'),
    path('invoices/<int:pk>/cancel', views.void, name='void'),
    path('shifts/', views.shift_list, name='shifts'),
    path('shifts/<int:pk>', views.shift, name='shift'),
]
