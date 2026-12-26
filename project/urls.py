"""project URL Configuration

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/3.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path , include
from django.conf.urls.static import static
from django.conf import settings
from django.contrib.sitemaps.views import sitemap
from product import lists
from settings.seo import SITEMAPS, robots
from settings.views import home, info_page, set_theme

urlpatterns = [
    path('dj-rest-auth/', include('dj_rest_auth.urls')),
    path('accounts/', include('django.contrib.auth.urls')),
    path('accounts/', include('accounts.urls', namespace='accounts')),
    path('', home, name='home'),
    path('theme/', set_theme, name='set_theme'),
    path('about/', info_page, {'template': 'about'}, name='about'),
    path('contact/', info_page, {'template': 'contact'}, name='contact'),
    path('faq/', info_page, {'template': 'faq'}, name='faq'),
    path('wishlist/', lists.wishlist, name='wishlist'),
    path('wishlist/<int:pk>', lists.toggle_wishlist, name='toggle_wishlist'),
    path('compare/', lists.compare, name='compare'),
    path('compare/<int:pk>', lists.toggle_compare, name='toggle_compare'),
    path('sitemap.xml', sitemap, {'sitemaps': SITEMAPS}, name='sitemap'),
    path('robots.txt', robots, name='robots'),
    path('sales/', include('sales.urls')),
    path('stock/', include('inventory.urls')),
    path('', include('content.urls')),
    path('admin/', admin.site.urls),
    path('products/',include('product.urls',namespace='products')),
    path('orders/',include('orders.urls',namespace='orders')),
    path('i18n/', include('django.conf.urls.i18n')),   

]


if settings.DEBUG_TOOLBAR:
    urlpatterns.append(path('__debug__/', include('debug_toolbar.urls')))

# Only active in development; serve /media/ from the web server in production.
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
