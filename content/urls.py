from django.urls import path

from . import views

app_name = 'content'

urlpatterns = [
    path('blog/', views.blog, name='blog'),
    path('blog/<slug:slug>/', views.article, name='article'),
    path('pages/<slug:slug>/', views.page, name='page'),
]
