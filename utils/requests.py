from django.utils.http import url_has_allowed_host_and_scheme


def is_ajax(request):
    return request.headers.get('X-Requested-With') == 'XMLHttpRequest'


def safe_next(request, default):
    """The address the form asked to return to, as long as it is on this site."""
    target = request.POST.get('next', '')
    return target if url_has_allowed_host_and_scheme(target, {request.get_host()}, request.is_secure()) else default
