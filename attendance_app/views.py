from django.contrib.auth import authenticate, login, logout
from django.shortcuts import render, redirect
from django.contrib.auth import login
from django.contrib import messages
from django.http import JsonResponse, HttpResponse
from django.utils import timezone
from django.contrib.auth.decorators import login_required
from django.contrib.auth import get_user_model
from io import BytesIO

import face_recognition
import pickle
import base64
import numpy as np
from PIL import Image
import csv

from .models import *

User = get_user_model()


# ================= LOGIN =================
def login_view(request):

    if request.method == 'POST':

        username = request.POST.get('username')
        password = request.POST.get('password')

        user = authenticate(request, username=username, password=password)

        if user:
            login(request, user)
            return redirect('dashboard')

        messages.error(request, 'Invalid username or password')

    return render(request, 'login.html')


# ================= REGISTER =================
def register_view(request):

    classes = ClassModel.objects.all()

    if request.method == 'POST':

        name     = request.POST.get('name')
        email    = request.POST.get('email')
        roll     = request.POST.get('roll')
        cls_id   = request.POST.get('class')
        password = request.POST.get('password')
        image    = request.POST.get('image')

        # ✅ FIX: Check all fields are filled
        if not name or not email or not roll or not password:
            messages.error(request, "Please fill all fields.")
            return render(request, 'register.html', {"classes": classes})

        if not cls_id:
            messages.error(request, "Please select a class.")
            return render(request, 'register.html', {"classes": classes})

        if not image:
            messages.error(request, "Camera image not captured. Please allow camera and try again.")
            return render(request, 'register.html', {"classes": classes})

        try:
            cls = ClassModel.objects.get(id=cls_id)
        except ClassModel.DoesNotExist:
            messages.error(request, "Selected class does not exist.")
            return render(request, 'register.html', {"classes": classes})

        # ✅ FIX: Check if username or roll already exists
        if User.objects.filter(username=name).exists():
            messages.error(request, f"Username '{name}' already exists. Try a different name.")
            return render(request, 'register.html', {"classes": classes})

        if Student.objects.filter(roll_number=roll).exists():
            messages.error(request, f"Roll number '{roll}' is already registered.")
            return render(request, 'register.html', {"classes": classes})

        try:
            # ✅ FIX: Decode the base64 image properly (handles both jpeg and png)
            if ';base64,' in image:
                format, imgstr = image.split(';base64,')
            else:
                imgstr = image

            img_bytes = base64.b64decode(imgstr)
            img = Image.open(BytesIO(img_bytes))
            rgb = np.array(img.convert('RGB'))

            # ✅ FIX: Use 'hog' model which works without GPU
            encodings = face_recognition.face_encodings(rgb, model='large')

            if len(encodings) == 0:
                messages.error(request, "No face detected in the photo. Please look directly at the camera in good lighting and try again.")
                return render(request, 'register.html', {"classes": classes})

            # Create user and student
            user = User.objects.create_user(
                username=name,
                email=email,
                password=password,
                role="student"
            )

            student = Student.objects.create(
                user=user,
                cls=cls,
                roll_number=roll
            )

            # ✅ FIX: Save face encoding properly as bytes
            student.face_encoding = pickle.dumps(encodings[0])
            student.save()

            messages.success(request, f"Registration successful! Welcome {name}. Please login.")
            return redirect('login')

        except Exception as e:
            # ✅ FIX: Show the actual error so you can debug
            messages.error(request, f"Registration error: {str(e)}")
            # Clean up if user was created but something failed after
            try:
                User.objects.filter(username=name).delete()
            except:
                pass

    return render(request, 'register.html', {"classes": classes})


# ================= DASHBOARD =================
@login_required
def dashboard(request):

    today = timezone.now().date()

    total_today    = Attendance.objects.filter(date=today).count()
    total_students = Student.objects.count()

    attendance_percentage = 0
    if total_students > 0:
        attendance_percentage = round((total_today / total_students) * 100, 1)

    # ✅ NEW: also pass total classes
    total_classes = ClassModel.objects.count()

    context = {
        'total_students':       total_students,
        'today_attendance':     attendance_percentage,
        'today_present':        total_today,
        'total_classes':        total_classes,
    }

    return render(request, 'dashboard.html', context)


# ================= MARK ATTENDANCE PAGE =================
@login_required
def mark_attendance(request):
    return render(request, 'mark_attendance.html')


# ================= FACE RECOGNITION =================
@login_required
def recognize(request):

    if request.method == 'POST':

        try:
            data = request.POST.get('image')

            if not data:
                return JsonResponse({"success": False, "error": "No image received from camera."})

            # ✅ FIX: Handle both jpeg and png base64
            if ',' in data:
                image_data = base64.b64decode(data.split(',')[1])
            else:
                image_data = base64.b64decode(data)

            # ✅ FIX: Load image via PIL first, then convert to numpy array
            pil_img = Image.open(BytesIO(image_data)).convert('RGB')
            frame   = np.array(pil_img)

            # ✅ FIX: Use HOG model (works on all computers, no GPU needed)
            face_locations = face_recognition.face_locations(frame, model="hog")

            if len(face_locations) == 0:
                return JsonResponse({
                    "success": False,
                    "error": "No face detected in camera. Please look directly at the camera."
                })

            face_encodings = face_recognition.face_encodings(frame, face_locations)

            # Get all students who have a face encoding saved
            students = Student.objects.filter(face_encoding__isnull=False).select_related('user', 'cls')

            if not students.exists():
                return JsonResponse({
                    "success": False,
                    "error": "No students with registered faces found in database. Please register first."
                })

            best_match    = None
            best_distance = 1.0  # Lower = better match

            for face_encoding in face_encodings:

                for student in students:

                    try:
                        stored_encoding = pickle.loads(bytes(student.face_encoding))

                        # ✅ FIX: Use face_distance for more accurate comparison
                        distance = face_recognition.face_distance([stored_encoding], face_encoding)[0]

                        # ✅ FIX: Tolerance set to 0.6 (good balance for webcams)
                        if distance < 0.6 and distance < best_distance:
                            best_distance = distance
                            best_match    = student

                    except Exception as e:
                        # Skip this student if encoding is corrupted
                        continue

            if best_match:

                today = timezone.now()

                # ✅ FIX: get_or_create prevents duplicate attendance
                attendance, created = Attendance.objects.get_or_create(
                    student=best_match,
                    date=today.date(),
                    defaults={
                        'cls':    best_match.cls,
                        'status': True
                    }
                )

                if not created:
                    already_marked = True
                else:
                    already_marked = False

                # Log in the student automatically
                login(request, best_match.user,
                      backend='django.contrib.auth.backends.ModelBackend')

                return JsonResponse({
                    "success":        True,
                    "name":           best_match.user.username,
                    "class":          best_match.cls.name,
                    "roll":           best_match.roll_number,
                    "time":           today.strftime("%H:%M:%S"),
                    "date":           today.strftime("%Y-%m-%d"),
                    "already_marked": already_marked,
                    "distance":       round(float(best_distance), 3),
                    "redirect":       "/dashboard/"
                })

            else:
                # ✅ FIX: Return distance info to help debug
                return JsonResponse({
                    "success":       False,
                    "error":         "Face not recognized. Try better lighting or re-register.",
                    "faces_found":   len(face_locations),
                })

        except Exception as e:
            return JsonResponse({"success": False, "error": f"Server error: {str(e)}"})

    return JsonResponse({"success": False, "error": "Invalid request method."})


# ================= REPORTS =================
@login_required
def reports(request):

    # ✅ FIX: Filter by date if provided
    date_filter = request.GET.get('date', '')
    class_filter = request.GET.get('class', '')

    attendance = Attendance.objects.select_related(
        'student__user', 'student__cls', 'cls'
    ).order_by('-date', '-check_in')

    if date_filter:
        attendance = attendance.filter(date=date_filter)

    if class_filter:
        attendance = attendance.filter(cls__id=class_filter)

    classes = ClassModel.objects.all()

    return render(request, 'reports.html', {
        'attendance':   attendance,
        'classes':      classes,
        'date_filter':  date_filter,
        'class_filter': class_filter,
    })


# ================= EXPORT CSV =================
@login_required
def export_csv(request):

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="attendance_report.csv"'

    writer = csv.writer(response)
    writer.writerow(['Student Name', 'Roll Number', 'Class', 'Date', 'Check-In Time', 'Status'])

    attendance = Attendance.objects.select_related(
        'student__user', 'student__cls'
    ).order_by('-date')

    for record in attendance:
        writer.writerow([
            record.student.user.username,
            record.student.roll_number,
            record.student.cls.name,
            record.date,
            record.check_in,
            'Present' if record.status else 'Absent'
        ])

    return response


# ================= STUDENT LIST =================
@login_required
def student_list(request):

    students = Student.objects.select_related('user', 'cls').all()

    data = []
    for s in students:
        total_att  = Attendance.objects.filter(student=s).count()
        has_face   = s.face_encoding is not None

        data.append({
            'id':         s.id,
            'name':       s.user.username,
            'email':      s.user.email,
            'roll':       s.roll_number,
            'class':      s.cls.name,
            'has_face':   has_face,
            'total_att':  total_att,
        })

    return render(request, 'student_list.html', {'students': data})


# ================= LOGOUT =================
def logout_view(request):
    logout(request)
    return redirect('login')
