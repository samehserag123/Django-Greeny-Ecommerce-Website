"""What search engines and link previews need."""
from django.conf import settings
from django.contrib.sitemaps import Sitemap
from django.http import HttpResponse
from django.urls import reverse

from content.models import Article, Page
from product.models import Brand, Product


def product_data(request, product):
    """schema.org description of a product, so search results can show its price and rating."""
    data = {
        '@context': 'https://schema.org', '@type': 'Product',
        'name': product.display_name,
        'description': product.display_subtitle,
        'image': request.build_absolute_uri(product.image.url),
        'sku': str(product.sku),
        'offers': {
            '@type': 'Offer',
            'url': request.build_absolute_uri(product.get_absolute_url()),
            'price': f'{product.price:.2f}',
            'priceCurrency': settings.CURRENCY_CODE.upper(),
            'availability': 'https://schema.org/' + ('OutOfStock' if product.sold_out else 'InStock'),
        },
    }
    if product.brand:
        data['brand'] = {'@type': 'Brand', 'name': product.brand.display_name}
    reviews = len(product.product_review.all())
    if reviews:
        data['aggregateRating'] = {
            '@type': 'AggregateRating', 'ratingValue': product.avg_rate(), 'reviewCount': reviews}
    return data


class PagesSitemap(Sitemap):
    def items(self):
        names = ['home', 'products:product_list', 'products:brand_list', 'content:blog', 'about', 'contact', 'faq']
        return [reverse(name) for name in names] + [p.get_absolute_url() for p in Page.objects.filter(is_published=True)]

    def location(self, item):
        return item


class ProductSitemap(Sitemap):
    def items(self):
        return Product.objects.filter(is_active=True).order_by('id')


class BrandSitemap(Sitemap):
    def items(self):
        return Brand.objects.filter(is_active=True, product_brand__is_active=True).distinct().order_by('id')


class ArticleSitemap(Sitemap):
    def items(self):
        return Article.published()


SITEMAPS = {'pages': PagesSitemap, 'products': ProductSitemap, 'brands': BrandSitemap, 'articles': ArticleSitemap}


def robots(request):
    lines = ['User-agent: *', 'Disallow: /admin/', 'Disallow: /accounts/', 'Disallow: /orders/', 'Disallow: /sales/', 'Disallow: /stock/',
             'Disallow: /wishlist/',
             'Disallow: /compare/', f"Sitemap: {request.build_absolute_uri(reverse('sitemap'))}"]
    return HttpResponse('\n'.join(lines), content_type='text/plain')
