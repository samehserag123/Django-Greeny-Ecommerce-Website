from django.urls import path, re_path

from .views import Signup, dashboard, delete_contact, profile, send_email, user_activate

app_name = 'accounts'

urlpatterns = [
    path('<str:username>/activate', user_activate, name='user_activate'),
    path('dashboard', dashboard, name='dashboard'),
    path('profile/', profile, name='profile'),
    re_path(r'^profile/(?P<kind>phone|address)/(?P<pk>\d+)/delete$', delete_contact, name='delete_contact'),
    path('signup/', Signup, name='signup'),
    path('send-email', send_email, name='send_email'),
]
