from django.shortcuts import get_object_or_404
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from product.models import Product

from . import emails, services
from .models import Order
from .serializers import CartSerializer, OrderListSerializer


class IsOwner(IsAuthenticated):
    """The username in the URL has to be the signed-in user's own."""
    def has_permission(self, request, view):
        return super().has_permission(request, view) and request.user.username == view.kwargs['username']


class OrderListApi(generics.ListAPIView):
    serializer_class = OrderListSerializer
    permission_classes = [IsOwner]

    def list(self, request, *args, **kwargs):
        orders = Order.objects.filter(user=request.user)
        return Response(OrderListSerializer(orders, many=True).data)


class CreateOrder(generics.GenericAPIView):
    serializer_class = CartSerializer
    permission_classes = [IsOwner]

    def post(self, request, *args, **kwargs):
        try:
            order = services.place_order(request.user, {})
        except services.OutOfStock:
            return Response({'status': 'error', 'message': 'some products ran out, check the cart'}, status=409)
        if order is None:
            return Response({'status': 'error', 'message': 'cart is empty'}, status=400)
        emails.order_placed(request, order)
        return Response({'status': 'created', 'message': 'order created successfully', 'code': order.code})


class CartDetailApi(generics.GenericAPIView):
    serializer_class = CartSerializer
    permission_classes = [IsOwner]

    def get(self, request, *args, **kwargs):
        return Response({'cart': CartSerializer(services.get_active_cart(request.user)).data})

    def post(self, request, *args, **kwargs):
        product = self.get_product(request)
        try:
            quantity = int(request.data.get('quantity', 1))
        except (TypeError, ValueError):
            return Response({'status': 'error', 'message': 'quantity must be a number'}, status=400)
        quantity = services.set_quantity(services.get_active_cart(request.user), product, quantity)
        if not quantity:
            return Response({'status': 'error', 'message': 'sold out'}, status=409)
        return Response({'status': 'created', 'quantity': quantity})

    def delete(self, request, *args, **kwargs):
        product = self.get_product(request)
        services.get_active_cart(request.user).cart_detail.filter(product=product).delete()
        return Response({'status': 'deleted', 'message': 'deleted successfully'})

    def get_product(self, request):
        product_id = str(request.data.get('product_id', ''))
        return get_object_or_404(Product, pk=product_id if product_id.isdigit() else 0, is_active=True)
