from rest_framework.decorators import api_view
from rest_framework.response import Response
from .models import Product, Brand
from .serializers import ProductSerializer, BrandSerializer, BrandDetailSerializer, ProductDetailSerializer
from rest_framework.generics import ListAPIView , RetrieveAPIView, RetrieveUpdateDestroyAPIView
from django_filters.rest_framework import DjangoFilterBackend
from .mypagination import ProductPagination
from rest_framework import filters
from .myfilters import ProductFilter
from rest_framework.permissions import SAFE_METHODS, IsAdminUser


class IsAdminOrReadOnly(IsAdminUser):
    def has_permission(self, request, view):
        return request.method in SAFE_METHODS or super().has_permission(request, view)


@api_view(['GET'])
def product_list_api(request):
    query = Product.objects.filter(is_active=True)
    data = ProductSerializer(query,many=True).data
    return Response({'data': data})



class ProductListApi(ListAPIView):
    serializer_class = ProductSerializer
    queryset = Product.objects.filter(is_active=True)
    pagination_class = ProductPagination
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    ordering_fields = ['price', 'brand']
    filterset_class =  ProductFilter
    filterset_fields = ['name']



class ProductDetailAPI(RetrieveUpdateDestroyAPIView):
    serializer_class = ProductDetailSerializer
    permission_classes = [IsAdminOrReadOnly]
    queryset = Product.objects.filter(is_active=True) 
    lookup_field = 'slug'   



class BrandApi(ListAPIView):
    serializer_class = BrandSerializer
    queryset = Brand.objects.filter(is_active=True)



class BrandDetailApi(RetrieveUpdateDestroyAPIView):
    serializer_class = BrandDetailSerializer
    permission_classes = [IsAdminOrReadOnly]
    queryset = Brand.objects.filter(is_active=True)
    lookup_field = 'slug'        
