from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("download/merged/", views.download_merged, name="download_merged"),
]
