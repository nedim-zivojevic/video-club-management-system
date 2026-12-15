from django.urls import path, include
from .views import *

urlpatterns = [
    path("accounts/", include("django.contrib.auth.urls")),
    path("dashboard/", dashboard, name="dashboard"),
    path("dashboard/data/", dashboard_data, name="dashboard_data"),
    path('mylogin/', login_page, name='login_page'),
    path('password_change/', password_change, name='password_change'), 
    path("", home, name="home"),
    path("new/<int:pk>/", create_customer, name="create_customer"), 
    path("edit/<int:pk>/", edit_customer, name="edit_customer"), 
    path("delete/<int:pk>/", delete_customer, name="delete_customer"), 
    path("newp/<int:pk>/", create_rental, name="create_rental"),
    path("editp/<int:pk>/", edit_rental, name="edit_rental"), 
    path("deletep/<int:pk>/", delete_rental, name="delete_rental"),  
    path("gohome/<str:search_term>/", return_to_home, name="return_to_home"),
    path("pdf/<int:pk>/", rental_report, name="rental_report"),
    
]
