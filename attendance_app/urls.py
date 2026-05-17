from django.urls import path
from . import views

urlpatterns = [

    path('',                  views.login_view,     name='login'),
    path('register/',         views.register_view,  name='register'),
    path('dashboard/',        views.dashboard,      name='dashboard'),
    path('mark-attendance/',  views.mark_attendance,name='mark_attendance'),
    path('recognize/',        views.recognize,      name='recognize'),
    path('reports/',          views.reports,        name='reports'),
    path('export-csv/',       views.export_csv,     name='export_csv'),      
    path('students/',         views.student_list,   name='student_list'),    
    path('logout/',           views.logout_view,    name='logout'),

]
