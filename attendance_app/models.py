from django.db import models
from django.contrib.auth.models import AbstractUser
import face_recognition
import pickle
import numpy as np
from PIL import Image
from django.db import models
import face_recognition
import numpy as np
import pickle
from PIL import Image


# ==============================
# USER MODEL
# ==============================

class UserProfile(AbstractUser):

    ROLE_CHOICES = [
        ('admin', 'Admin'),
        ('faculty', 'Faculty'),
        ('student', 'Student'),
        ('parent', 'Parent'),
    ]

    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default='student')
    phone = models.CharField(max_length=15, blank=True)


# ==============================
# CLASS MODEL
# ==============================

class ClassModel(models.Model):

    name = models.CharField(max_length=100)
    number = models.IntegerField()

    def __str__(self):
        return self.name


# ==============================
# FACULTY MODEL
# ==============================

class Faculty(models.Model):

    user = models.OneToOneField(
        UserProfile,
        on_delete=models.CASCADE,
        limit_choices_to={'role': 'faculty'}
    )

    faculty_type = models.CharField(
        max_length=20,
        choices=[('sub', 'Subject Teacher'), ('full', 'Class Teacher')]
    )

    classes = models.ManyToManyField(ClassModel)

    def __str__(self):
        return self.user.username


# ==============================
# STUDENT MODEL
# ==============================
class Student(models.Model):
    
    user = models.OneToOneField(
        UserProfile,
        on_delete=models.CASCADE,
        limit_choices_to={'role': 'student'}
    )

    cls = models.ForeignKey(ClassModel, on_delete=models.CASCADE)

    roll_number = models.CharField(max_length=20, unique=True)

    face_image = models.ImageField(upload_to='faces/', blank=True)

    face_encoding = models.BinaryField(blank=True, null=True)

    def save(self, *args, **kwargs):

        super().save(*args, **kwargs)

        if self.face_image:

            try:

                img = Image.open(self.face_image.path)

                rgb = np.array(img.convert('RGB'))

                face_locations = face_recognition.face_locations(rgb)

                encodings = face_recognition.face_encodings(rgb, face_locations)

                if encodings:
                    self.face_encoding = pickle.dumps(encodings[0])
                    super().save(update_fields=['face_encoding'])

            except Exception as e:
                print("Face encoding error:", e)

    def __str__(self):
        return self.user.username

# ==============================
# PARENT MODEL
# ==============================

class Parent(models.Model):

    user = models.OneToOneField(
        UserProfile,
        on_delete=models.CASCADE,
        limit_choices_to={'role': 'parent'}
    )

    students = models.ManyToManyField(Student)

    def __str__(self):
        return self.user.username


# ==============================
# LECTURE SCHEDULE
# ==============================

class LectureSchedule(models.Model):

    DAYS = [
        ('Mon', 'Monday'),
        ('Tue', 'Tuesday'),
        ('Wed', 'Wednesday'),
        ('Thu', 'Thursday'),
        ('Fri', 'Friday'),
    ]

    faculty = models.ForeignKey(Faculty, on_delete=models.CASCADE)

    cls = models.ForeignKey(ClassModel, on_delete=models.CASCADE)

    day = models.CharField(max_length=3, choices=DAYS)

    time_start = models.TimeField()

    time_end = models.TimeField()

    def __str__(self):
        return f"{self.faculty} - {self.cls}"


# ==============================
# ATTENDANCE MODEL
# ==============================

class Attendance(models.Model):

    student = models.ForeignKey(Student, on_delete=models.CASCADE)

    cls = models.ForeignKey(ClassModel, on_delete=models.CASCADE)

    schedule = models.ForeignKey(
        LectureSchedule,
        on_delete=models.CASCADE,
        null=True,
        blank=True
    )

    date = models.DateField(auto_now_add=True)

    check_in = models.TimeField(auto_now_add=True)

    status = models.BooleanField(default=True)

    class Meta:
        unique_together = ['student', 'date']

    def __str__(self):
        return f"{self.student.user.username} - {self.date}"


# ==============================
# SUBJECT MODEL
# ==============================

class Subject(models.Model):

    name = models.CharField(max_length=100)

    def __str__(self):
        return self.name


# ==============================
# MARKS MODEL
# ==============================

class Marks(models.Model):

    student = models.ForeignKey(Student, on_delete=models.CASCADE)

    subject = models.ForeignKey(Subject, on_delete=models.CASCADE)

    marks_obtained = models.FloatField()

    total_marks = models.FloatField()

    exam_date = models.DateField(auto_now_add=True)

    def percentage(self):

        return round((self.marks_obtained / self.total_marks) * 100, 2)

    def __str__(self):

        return f"{self.student.user.username} - {self.subject.name}"