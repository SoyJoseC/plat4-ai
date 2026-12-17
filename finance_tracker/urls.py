from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

from cashflow.auth_views import LoginForm, SignUpView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("login/", auth_views.LoginView.as_view(authentication_form=LoginForm, redirect_authenticated_user=True), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("signup/", SignUpView.as_view(), name="signup"),
    path("", include("cashflow.urls")),
]
