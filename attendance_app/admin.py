from django.contrib import admin
from .models import *

@admin.register(ClassModel)
class ClassAdmin(admin.ModelAdmin):
    list_display = ['name', 'number']

@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ['user', 'roll_number', 'cls']
    list_filter = ['cls']

@admin.register(Faculty)
class FacultyAdmin(admin.ModelAdmin):
    list_display = ['user', 'faculty_type']
    filter_horizontal = ['classes']

@admin.register(Parent, LectureSchedule, Attendance, UserProfile)
class DefaultAdmin(admin.ModelAdmin):
    pass
