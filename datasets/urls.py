from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("workspace/", views.workspace_page, {"page": "dashboard"}, name="dashboard"),
    path("workspace/upload/", views.workspace_page, {"page": "upload"}, name="upload"),
    path("workspace/cleaning/", views.workspace_page, {"page": "cleaning"}, name="cleaning_report"),
    path("workspace/insights/", views.workspace_page, {"page": "insights"}, name="data_insights"),
    path("workspace/charts/", views.workspace_page, {"page": "charts"}, name="charts"),
    path("workspace/export/", views.workspace_page, {"page": "export"}, name="export"),
    path("download/merged/", views.download_merged, name="download_merged"),
    path("download/insights-pdf/", views.download_insights_pdf, name="download_insights_pdf"),
]
