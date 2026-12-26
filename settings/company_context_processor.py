from .models import Company


def get_company(request):
    return {'company': Company.objects.order_by('id').last()}
