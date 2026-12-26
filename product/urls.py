from django.urls import path

from .api import BrandApi, BrandDetailApi, ProductDetailAPI, ProductListApi, product_list_api
from .views import (Product_list_debug, add_review, brand_detail, brand_list, product_detail,
                    product_list)

app_name = 'product'

urlpatterns = [
    path('', product_list, name='product_list'),

    # api
    path('api/list', product_list_api, name='product_list_api'),
    path('api/list/cbv', ProductListApi.as_view()),
    path('api/list/cbv/brands', BrandApi.as_view()),
    path('api/list/cbv/brands/<slug:slug>', BrandDetailApi.as_view()),
    path('api/list/cbv/<slug:slug>', ProductDetailAPI.as_view()),

    path('debug', Product_list_debug, name='product_list_debug'),
    path('brands/', brand_list, name='brand_list'),
    path('brands/<slug:slug>', brand_detail, name='brand_detail'),
    path('<slug:slug>', product_detail, name='product_detail'),
    path('<slug:slug>/add-review', add_review, name='add_review'),
]
