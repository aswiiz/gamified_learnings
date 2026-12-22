from django.contrib import messages
from django.db.models import Sum
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.csrf import csrf_exempt
from ai_twinapp import models
from .models import Teacher, register, TeacherUpload, GeneratedQuestion, StudentPerformance, ConsolidatedScore, StudentEnrollment, QuizPauseState


UNIVERSITY_CHOICES = [
    'Calicut University',
    'Kannur University',
    'MG University',
    'Kerala University',
    'Cochin University (CUSAT)',
    'APJ Abdul Kalam Technological University',
    'Bharathiar University',
    'Bharathidasan University',
    'Anna University',
    'Other',
]

COURSE_CHOICES = [
    'BSc Computer Science',
    'BSc Information Technology',
    'BCA',
    'BCom',
    'BCom Computer Application',
    'BA',
    'BSc Mathematics',
    'BSc Physics',
    'BTech',
    'Other',
]

SUBJECT_CHOICES = [
    'Computer Science',
    'Data Structures and Algorithms',
    'Python Programming',
    'Java Programming',
    'C Programming',
    'Web Development',
    'Database Management Systems',
    'Operating Systems',
    'Computer Networks',
    'Artificial Intelligence',
    'Machine Learning',
    'Software Engineering',
    'Microprocessors',
    'Other',
]


def index(request):
    return render(request, 'index.html')


# â”€â”€â”€ Student Registration & Auth â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

def user_register(request):
    if request.method == 'POST':
        name = request.POST.get('name')
        email = request.POST.get('email')
        password = request.POST.get('password')
      
        semester = request.POST.get('semester')
        university = request.POST.get('university')
        course = request.POST.get('course')
        subjects = request.POST.get('subjects', '')

        if register.objects.filter(email=email).exists():
            messages.error(request, 'Email already exists! Please use a different email or login.')
            return render(request, 'register.html', {'universities': UNIVERSITY_CHOICES, 'courses': COURSE_CHOICES})

        user = register(
            name=name,
            email=email,
            password=password,
            
            semester=semester,
            university=university,
            course=course,
            subjects=subjects,
        )
        user.save()

        # Auto-enroll student under matching approved teachers (same university)
        matched_teachers = Teacher.objects.filter(university=university, is_approved=True)
        for teacher in matched_teachers:
            # Collect teacher's subjects
            teacher_subjects = [
                s for s in [teacher.subject1, teacher.subject2, teacher.subject3, teacher.subject4]
                if s
            ]
            # Use the first matching subject as the enrollment subject
            enrollment_subject = teacher_subjects[0] if teacher_subjects else ''
            StudentEnrollment.objects.get_or_create(
                student=user,
                teacher=teacher,
                defaults={'subject': enrollment_subject, 'status': 'PENDING'},
            )

        messages.success(request, 'Registration successful! Your enrollment request has been sent to your teacher. Please wait for approval.')
        return redirect('login')

    return render(request, 'register.html', {'universities': UNIVERSITY_CHOICES, 'courses': COURSE_CHOICES})


def verify_otp(request):
    return redirect('register')


def login(request):
    if request.method == 'POST':
        email = request.POST.get('email')
        password = request.POST.get('password')
        try:
            user = models.register.objects.get(email=email)
            if user.password == password:
                # Check if this student has at least one APPROVED enrollment
                approved = StudentEnrollment.objects.filter(student=user, status='APPROVE').exists()
                if not approved:
                    return HttpResponse("<script>alert('Your account is pending teacher approval. Please wait for your teacher to approve your enrollment.');window.location.href='/login/';</script>")
                request.session['email'] = email
                return HttpResponse("<script>alert('Login Success');window.location.href='/home/';</script>")
            else:
                return HttpResponse("<script>alert('Invalid password');window.location.href='/login/';</script>")
        except models.register.DoesNotExist:
            return HttpResponse("<script>alert('Invalid Email');window.location.href='/login/';</script>")
    return render(request, 'login.html')


def home(request):
    email = request.session.get('email')
    student = None
    if email:
        try:
            student = models.register.objects.get(email=email)
        except models.register.DoesNotExist:
            pass
    return render(request, 'home.html', {'student': student})


def profile(request):
    if 'email' in request.session:
        email = request.session['email']
        try:
            user = models.register.objects.get(email=email)
            return render(request, 'profile.html', {'user': user})
        except models.register.DoesNotExist:
            return HttpResponse("<script>alert('user not found');window.location.href='/login/';</script>")
    return HttpResponse("<script>alert('user not found');window.location.href='/login/';</script>")


def editprofile(request):
    email = request.session.get('email')
    if not email:
        return HttpResponse("<script>alert('Please login first');window.location.href='/login/';</script>")
    try:
        user = register.objects.get(email=email)
    except register.DoesNotExist:
        return HttpResponse("<script>alert('User not found');window.location.href='/login/';</script>")

    if request.method == 'POST':
        user.name = request.POST.get('name')
        user.contact = request.POST.get('contact')
        user.semester = request.POST.get('semester')
        user.university = request.POST.get('university')
        user.course = request.POST.get('course')
        user.subjects = request.POST.get('subjects')
        user.save()
        return HttpResponse("<script>alert('Profile updated successfully');window.location.href='/profile/';</script>")

    return render(request, 'editprofile.html', {'user': user, 'universities': UNIVERSITY_CHOICES, 'courses': COURSE_CHOICES, 'subject_choices': SUBJECT_CHOICES})


def logout(request):
    request.session.flush()
    return redirect('index')


# â”€â”€â”€ Admin â”€â”€â”€

def adminlogin(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        if username == os.environ.get('ADMIN_USERNAME', 'ADMIN') and password == os.environ.get('ADMIN_PASSWORD', 'admin'):
            request.session['username'] = username
            return redirect('adminhome')
        elif username == 'ADMIN':
            return HttpResponse('Invalid Username!')
        else:
            return HttpResponse('Invalid Password!')
    return render(request, 'adminlogin.html')


def adminhome(request):
    total_users    = models.register.objects.count()
    total_teachers = models.Teacher.objects.count()
    approved_teachers = models.Teacher.objects.filter(is_approved=True).count()
    pending_teachers  = models.Teacher.objects.filter(is_approved=False).count()
    total_uploads  = models.TeacherUpload.objects.count()
    total_questions = models.GeneratedQuestion.objects.count()
    total_performances = models.StudentPerformance.objects.count()
    return render(request, 'adminhome.html', {
        'total_users':       total_users,
        'total_teachers':    total_teachers,
        'approved_teachers': approved_teachers,
        'pending_teachers':  pending_teachers,
        'total_uploads':     total_uploads,
        'total_questions':   total_questions,
        'total_performances': total_performances,
    })


def userlist(request):
    user = models.register.objects.all()
    return render(request, 'userlist.html', {'user': user})


def deleteuserlist(request, id):
    models.register.objects.filter(id=id).delete()
    return redirect('userlist')


def delete_teacher(request, id):
    models.Teacher.objects.get(id=id).delete()
    return redirect('adminteacherlist')


# â”€â”€â”€ Teacher â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

def teacherregistration(request):
    if request.method == 'POST':
        name = request.POST.get('name')
        email = request.POST.get('email')
        password = request.POST.get('password')
       
        university = request.POST.get('university')
        course = request.POST.get('course')
        subject1 = request.POST.get('subject1', '').strip()
        subject2 = request.POST.get('subject2', '').strip()
        subject3 = request.POST.get('subject3', '').strip()
        subject4 = request.POST.get('subject4', '').strip()
     

        if models.Teacher.objects.filter(email=email).exists():
            return HttpResponse("<script>alert('Email already exists');window.location.href='/teacherregistration/';</script>")

        teacher = models.Teacher(
            name=name, email=email, password=password,
          
            university=university, course=course,
            subject1=subject1 or None,
            subject2=subject2 or None,
            subject3=subject3 or None,
            subject4=subject4 or None,
            
        )
        teacher.save()
        return HttpResponse("<script>alert('Registration Successful');window.location.href='/teacherlogin/';</script>")

    return render(request, 'teacherregistration.html', {'universities': UNIVERSITY_CHOICES, 'courses': COURSE_CHOICES, 'subjects': SUBJECT_CHOICES})


def adminteacherlist(request):
    teacher = models.Teacher.objects.all().order_by('-created_at')
    return render(request, 'adminteacherlist.html', {'teacher': teacher})


def approveteacher(request, teacherid):
    teacher = models.Teacher.objects.get(id=teacherid)
    teacher.is_approved = True
    teacher.is_rejected = False
    teacher.status = 'APPROVE'
    teacher.save()
    return redirect('adminteacherlist')


def rejectteacher(request, teacherid):
    teacher = models.Teacher.objects.get(id=teacherid)
    teacher.is_approved = False
    teacher.is_rejected = True
    teacher.status = 'REJECT'
    teacher.save()
    return redirect('adminteacherlist')


def teacherlogin(request):
    if request.method == 'POST':
        email = request.POST.get('email')
        password = request.POST.get('password')
        try:
            user = models.Teacher.objects.get(email=email)
            if user.status.lower() == 'pending':
                return HttpResponse("<script>alert('Your account is pending approval');window.location.href='/teacherlogin/';</script>")
            if user.status.upper() == 'REJECT':
                return HttpResponse("<script>alert('Your account has been rejected');window.location.href='/teacherlogin/';</script>")
            if user.password == password:
                request.session['teacher_email'] = user.email
                return HttpResponse("<script>alert('Login Success');window.location.href='/teacherhome/';</script>")
            else:
                return HttpResponse("<script>alert('Invalid password');window.location.href='/teacherlogin/';</script>")
        except models.Teacher.DoesNotExist:
            return HttpResponse("<script>alert('Invalid Email');window.location.href='/teacherlogin/';</script>")
    return render(request, 'teacherlogin.html')


def teacherhome(request):
    teacher_email = request.session.get('teacher_email')
    if not teacher_email:
        return redirect('teacherlogin')
    teacher = get_object_or_404(Teacher, email=teacher_email, is_approved=True)

    # Fetch all uploads by this teacher, newest first, with prefetched questions
    uploads = (
        TeacherUpload.objects
        .filter(teacher=teacher)
        .prefetch_related('questions')
        .order_by('-uploaded_at')
    )

    # Build a list: each entry has the upload + questions grouped by subject/module/unit
    uploads_data = []
    for upload in uploads:
        qs = list(upload.questions.all().order_by('module_number', 'unit_name', 'question_type', 'id'))
        uploads_data.append({
            'upload': upload,
            'questions': qs,
            'total': len(qs),
        })

    return render(request, 'teacherhome.html', {
        'teacher': teacher,
        'uploads_data': uploads_data,
    })


def delete_upload(request, upload_id):
    """Delete an entire upload batch and all its questions (CASCADE)."""
    teacher_email = request.session.get('teacher_email')
    if not teacher_email:
        return redirect('teacherlogin')
    teacher = get_object_or_404(Teacher, email=teacher_email, is_approved=True)
    upload  = get_object_or_404(TeacherUpload, id=upload_id, teacher=teacher)
    upload.delete()
    return redirect('teacherhome')


def delete_question(request, question_id):
    """Delete a single generated question."""
    teacher_email = request.session.get('teacher_email')
    if not teacher_email:
        return redirect('teacherlogin')
    teacher  = get_object_or_404(Teacher, email=teacher_email, is_approved=True)
    question = get_object_or_404(GeneratedQuestion, id=question_id, upload__teacher=teacher)
    question.delete()
    return redirect('teacherhome')


def teacherprofile(request):
    if 'teacher_email' in request.session:
        email = request.session['teacher_email']
        try:
            user = models.Teacher.objects.get(email=email)
            return render(request, 'teacherprofile.html', {'user': user})
        except models.Teacher.DoesNotExist:
            return HttpResponse("<script>alert('user not found');window.location.href='/teacherlogin/';</script>")
    return HttpResponse("<script>alert('user not found');window.location.href='/teacherlogin/';</script>")


def teachereditprofile(request):
    if 'teacher_email' in request.session:
        email = request.session['teacher_email']
        try:
            user = models.Teacher.objects.get(email=email)
            if request.method == 'POST':
                user.name = request.POST.get('name')
                user.phone = request.POST.get('phone')
                user.university = request.POST.get('university')
                user.course = request.POST.get('course')
                user.subject1 = request.POST.get('subject1', '').strip() or None
                user.subject2 = request.POST.get('subject2', '').strip() or None
                user.subject3 = request.POST.get('subject3', '').strip() or None
                user.subject4 = request.POST.get('subject4', '').strip() or None
                user.save()
                return HttpResponse("<script>alert('Profile Update Success');window.location.href='/teacherprofile/';</script>")
            return render(request, 'teachereditprofile.html', {'user': user, 'universities': UNIVERSITY_CHOICES, 'courses': COURSE_CHOICES, 'subjects': SUBJECT_CHOICES})
        except models.Teacher.DoesNotExist:
            return HttpResponse("<script>alert('user not found');window.location.href='/teacherlogin/';</script>")
    return HttpResponse("<script>alert('page not found');window.location.href='/teacherlogin/';</script>")



from collections import defaultdict

from django.shortcuts import render, redirect, get_object_or_404

from .models import (
    register,
    Teacher,
    StudentEnrollment,
    StudentPerformance,
    GeneratedQuestion,
)


# ============================================================
# TEACHER STUDENTS
# ============================================================

def teacher_students(request):
    """
    Display only those students whose selected subject
    matches one of the subjects taught by the logged-in teacher.
    """

    teacher_email = request.session.get('teacher_email')

    if not teacher_email:
        return redirect('teacherlogin')

    # Get logged-in approved teacher
    teacher = get_object_or_404(
        Teacher,
        email=teacher_email,
        is_approved=True
    )

    # --------------------------------------------------------
    # Get teacher subjects
    # --------------------------------------------------------

    teacher_subjects = [
        teacher.subject1,
        teacher.subject2,
        teacher.subject3,
        teacher.subject4,
    ]

    # Remove empty values and normalize spaces
    teacher_subjects = [
        str(subject).strip()
        for subject in teacher_subjects
        if subject and str(subject).strip()
    ]

    # Used for case-insensitive matching
    teacher_subjects_normalized = {
        subject.strip().lower()
        for subject in teacher_subjects
    }

    # --------------------------------------------------------
    # Get all registered students
    # --------------------------------------------------------

    students = register.objects.all().order_by('name')

    # --------------------------------------------------------
    # Match student's selected subject with teacher subjects
    # --------------------------------------------------------

    matching_students = []

    for student in students:

        student_subject = (
            str(student.subjects).strip()
            if student.subjects
            else ''
        )

        if not student_subject:
            continue

        # Case-insensitive subject matching
        if student_subject.lower() in teacher_subjects_normalized:

            matching_students.append(student)

            # ------------------------------------------------
            # Create StudentEnrollment automatically
            # if matching enrollment does not already exist.
            #
            # Existing status will NOT be changed.
            # ------------------------------------------------

            enrollment, created = StudentEnrollment.objects.get_or_create(
                student=student,
                teacher=teacher,
                defaults={
                    'subject': student_subject,
                    'status': 'PENDING',
                }
            )

            # If enrollment already exists, make sure its
            # subject is synchronized with student's subject.
            if not created and enrollment.subject != student_subject:
                enrollment.subject = student_subject
                enrollment.save(update_fields=['subject'])

    # --------------------------------------------------------
    # Get enrollments for this teacher
    # --------------------------------------------------------

    enrollments = StudentEnrollment.objects.filter(
        teacher=teacher
    ).select_related(
        'student'
    ).order_by('-enrolled_at')

    # --------------------------------------------------------
    # Extra safety:
    # only show enrollments whose subject is currently
    # taught by this teacher.
    # --------------------------------------------------------

    filtered_enrollments = []

    for enrollment in enrollments:

        enrollment_subject = (
            str(enrollment.subject).strip().lower()
            if enrollment.subject
            else ''
        )

        if enrollment_subject in teacher_subjects_normalized:
            filtered_enrollments.append(enrollment)

    # â”€â”€ Group enrollments by subject â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    from collections import OrderedDict
    enrollments_by_subject = OrderedDict()
    for subj in teacher_subjects:
        enrollments_by_subject[subj] = []
    for enrollment in filtered_enrollments:
        subj_key = str(enrollment.subject).strip()
        if subj_key in enrollments_by_subject:
            enrollments_by_subject[subj_key].append(enrollment)
        else:
            # Match case-insensitively
            for key in enrollments_by_subject:
                if key.lower() == subj_key.lower():
                    enrollments_by_subject[key].append(enrollment)
                    break

    return render(
        request,
        'teacher_students.html',
        {
            'teacher':               teacher,
            'teacher_subjects':      teacher_subjects,
            'enrollments':           filtered_enrollments,
            'enrollments_by_subject': enrollments_by_subject,
        }
    )


# ============================================================
# APPROVE STUDENT
# ============================================================

def approve_student(request, enrollment_id):

    teacher_email = request.session.get('teacher_email')

    if not teacher_email:
        return redirect('teacherlogin')

    # Make sure this enrollment belongs to this teacher
    enrollment = get_object_or_404(
        StudentEnrollment,
        id=enrollment_id,
        teacher__email=teacher_email
    )

    enrollment.status = 'APPROVE'
    enrollment.save(update_fields=['status'])

    return redirect('teacher_students')


# ============================================================
# REJECT STUDENT
# ============================================================

def reject_student(request, enrollment_id):

    teacher_email = request.session.get('teacher_email')

    if not teacher_email:
        return redirect('teacherlogin')

    # Make sure this enrollment belongs to this teacher
    enrollment = get_object_or_404(
        StudentEnrollment,
        id=enrollment_id,
        teacher__email=teacher_email
    )

    enrollment.status = 'REJECT'
    enrollment.save(update_fields=['status'])

    return redirect('teacher_students')


# ============================================================
# TEACHER STUDENT PERFORMANCE
# ============================================================

def teacher_student_performance(request):
    """
    Show performance of all APPROVED students under the logged-in teacher.
    Includes consolidated scores and categorises students into:
      High Performance  (avg >= 70%)
      Average Performance (40% <= avg < 70%)
      Weak Performance   (avg < 40%)
    """

    teacher_email = request.session.get('teacher_email')
    if not teacher_email:
        return redirect('teacherlogin')

    teacher = get_object_or_404(Teacher, email=teacher_email, is_approved=True)

    # â”€â”€ Approved students â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    approved_enrollments = StudentEnrollment.objects.filter(
        teacher=teacher, status='APPROVE'
    ).select_related('student').order_by('student__name')

    approved_students = [e.student for e in approved_enrollments]

    # -- Compute fixed_total_possible from latest teacher uploads (batched) ----
    import json as _json_t

    def _tmarks_t(q):
        if q.question_type == 'short':
            return {'beginner': 2, 'intermediate': 3, 'advanced': 5}.get(q.difficulty, 3)
        if q.question_type == 'rearrange':
            try:
                n = len(_json_t.loads(q.rearrange_items or '[]'))
                return max(3, min(5, n))
            except Exception:
                return 4
        return 1  # mcq, debug

    teacher_subjects = [
        s for s in [teacher.subject1, teacher.subject2, teacher.subject3, teacher.subject4]
        if s
    ]

    fixed_total_possible = 0.0
    if teacher_subjects:
        # 1 query: all uploads for this teacher, sorted newest-first
        all_t_uploads = (
            TeacherUpload.objects
            .filter(teacher=teacher, subject__in=teacher_subjects)
            .order_by('subject', '-uploaded_at')
            .only('id', 'subject', 'uploaded_at')
        )
        latest_t_upload_ids = {}   # subject -> upload_id
        for u in all_t_uploads:
            if u.subject not in latest_t_upload_ids:
                latest_t_upload_ids[u.subject] = u.id

        if latest_t_upload_ids:
            # 1 query: all questions for those uploads
            t_questions = GeneratedQuestion.objects.filter(
                upload_id__in=latest_t_upload_ids.values()
            ).only('upload_id', 'question_type', 'difficulty', 'rearrange_items')

            from collections import defaultdict as _dd_tq
            tqs_by_upload = _dd_tq(list)
            for q in t_questions:
                tqs_by_upload[q.upload_id].append(q)

            for uid in latest_t_upload_ids.values():
                fixed_total_possible += sum(_tmarks_t(q) for q in tqs_by_upload[uid]) * 3

    fixed_total_possible = round(fixed_total_possible, 2)

    # -- Per-student performance rows -----------------------------------------
    performances = StudentPerformance.objects.filter(
        student__in=approved_students
    ).select_related('student').order_by(
        'student__name', 'subject', 'question_type', 'level'
    )

    student_data = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    for p in performances:
        student_data[p.student][p.subject][p.question_type].append(p)

    type_label_map = dict(GeneratedQuestion.QUESTION_TYPES)

    # Pre-fetch ALL performances for weekly grouping (single query)
    from collections import defaultdict as _dd2
    all_perfs_by_student = _dd2(list)
    for p in performances:
        all_perfs_by_student[p.student_id].append(p)

    # Consolidated scores per student
    consolidated_all = ConsolidatedScore.objects.filter(
        student__in=approved_students
    ).select_related('student')

    from collections import defaultdict as _dd
    cons_map = _dd(list)
    for cs in consolidated_all:
        cons_map[cs.student_id].append(cs)

    # -- Build rows with category ---------------------------------------------
    rows = []
    for student in approved_students:
        subj_data   = student_data.get(student, {})
        cons_scores = cons_map.get(student.id, [])

        # Aggregate totals from StudentPerformance
        total_score, total_time = 0, 0
        for type_map in subj_data.values():
            for type_perfs in type_map.values():
                for p in type_perfs:
                    total_score += p.score or 0
                    total_time  += p.time_taken or 0

        # Consolidated total (from ConsolidatedScore)
        cons_total_score    = sum(cs.total_score    for cs in cons_scores)
        cons_total_possible = sum(cs.total_possible for cs in cons_scores)

        # Earned score = consolidated if available, else raw sum
        earned_total = round(
            cons_total_score if cons_total_possible > 0 else total_score, 2
        )

        # Percentage against the fixed total from teacher's latest uploads
        pct = (earned_total / fixed_total_possible * 100) if fixed_total_possible > 0 else None

        if pct is None:
            category = 'no_attempt'
        elif pct >= 70:
            category = 'high'
        elif pct >= 40:
            category = 'average'
        else:
            category = 'weak'

        # Resolve question-type labels
        subjects_resolved = {}
        for subject, type_map in subj_data.items():
            types_resolved = {}
            for q_type, perfs in type_map.items():
                types_resolved[type_label_map.get(q_type, q_type)] = perfs
            subjects_resolved[subject] = types_resolved

        # Weekly performance for this student (uses fixed_total_possible as denominator)
        from datetime import date as _date, timedelta as _td
        LEVEL_MULT_W = {1: 1.0, 2: 1.5, 3: 2.0}
        all_student_perfs = sorted(
            all_perfs_by_student.get(student.id, []),
            key=lambda p: p.attempted_at
        )
        weekly_list = []
        if all_student_perfs:
            first_date   = all_student_perfs[0].attempted_at.date()
            first_monday = first_date - _td(days=first_date.weekday())
            week_buckets = {}
            for p in all_student_perfs:
                wn = (p.attempted_at.date() - first_monday).days // 7 + 1
                if wn not in week_buckets:
                    ws = first_monday + _td(weeks=wn - 1)
                    we = ws + _td(days=6)
                    week_buckets[wn] = {
                        'label': f"Week {wn}",
                        'date_range': f"{ws.strftime('%d %b')} - {we.strftime('%d %b %Y')}",
                        'score': 0.0, 'time': 0,
                        'attempts': 0, 'xp': 0,
                        'subjects': set(), 'types': set(),
                    }
                b = week_buckets[wn]
                b['score']    += p.score or 0
                b['time']     += p.time_taken or 0
                b['attempts'] += 1
                b['xp']       += int((p.score or 0) * 10 * LEVEL_MULT_W.get(p.level, 1.0))
                b['subjects'].add(p.subject)
                b['types'].add(type_label_map.get(p.question_type, p.question_type))
            for wn in sorted(week_buckets):
                b = week_buckets[wn]
                # pct = earned this week vs full possible (consistent denominator)
                pct_w = round(b['score'] / fixed_total_possible * 100) if fixed_total_possible > 0 else 0
                weekly_list.append({
                    'label':      b['label'],
                    'date_range': b['date_range'],
                    'score':      round(b['score'], 1),
                    'possible':   round(fixed_total_possible, 1),
                    'pct':        pct_w,
                    'time':       b['time'],
                    'attempts':   b['attempts'],
                    'xp':         b['xp'],
                    'subjects':   len(b['subjects']),
                    'types':      len(b['types']),
                })

        rows.append({
            'student':            student,
            'subjects':           subjects_resolved,
            'total_score':        round(total_score, 2),
            'total_possible':     fixed_total_possible,
            'total_time':         total_time,
            'cons_scores':        cons_scores,
            'cons_total_score':   round(cons_total_score, 2),
            'cons_total_possible':round(cons_total_possible, 2),
            'grand_score':        earned_total,
            'grand_possible':     fixed_total_possible,
            'pct':                round(pct, 1) if pct is not None else None,
            'category':           category,
            'weekly_list':        weekly_list,
        })

    # Split into categories
    high_rows       = [r for r in rows if r['category'] == 'high']
    average_rows    = [r for r in rows if r['category'] == 'average']
    weak_rows       = [r for r in rows if r['category'] == 'weak']
    no_attempt_rows = [r for r in rows if r['category'] == 'no_attempt']

    return render(request, 'teacher_student_performance.html', {
        'teacher':              teacher,
        'rows':                 rows,
        'high_rows':            high_rows,
        'average_rows':         average_rows,
        'weak_rows':            weak_rows,
        'no_attempt_rows':      no_attempt_rows,
        'types_list':           list(GeneratedQuestion.QUESTION_TYPES),
        'fixed_total_possible': fixed_total_possible,
    })






# # â”€â”€â”€ Upload & AI Question Generation â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# import json
# import os
# import threading
# from concurrent.futures import ThreadPoolExecutor, as_completed
# from openai import OpenAI
# from pypdf import PdfReader


# OPENAI_API_KEY = "REMOVED"  # set this in your environment, never hardcode
# OPENAI_MODEL   = "gpt-4o-mini"

# SEMESTER_SUBJECTS = {
#     '1': ['Fundamentals of Computers and Computational Thinking'],
#     '2': ['Fundamentals of Programming (C Language)'],
#     '3': ['Data Structures and Algorithm'],
#     '4': ['Python Programming'],
#     '5': ['Object Oriented Programming (Java)', 'Full Stack Web Development'],
#     '6': ['Introduction to Artificial Intelligence and Machine Learning'],
# }


# # Cap concurrent OpenAI calls so we don't blow through rate limits when
# # firing many tasks at once. Tune this to your account's tier.
# _API_SEMAPHORE = threading.Semaphore(25)


# def _read_pdf(file_obj) -> str:
#     reader = PdfReader(file_obj)
#     text = ""
#     for page in reader.pages:
#         t = page.extract_text()
#         if t:
#             text += t 
#     return text.strip()


# def _call_openai(client, prompt_text, temp=0.75, max_tok=1200):
#     """Call OpenAI API and parse the first JSON array from the response. One attempt only â€” retries are handled by the caller if needed."""
#     with _API_SEMAPHORE:
#         try:
#             r = client.chat.completions.create(
#                 model=OPENAI_MODEL,
#                 messages=[{"role": "user", "content": prompt_text}],
#                 temperature=temp,
#                 max_tokens=max_tok,
#             )
#             raw = r.choices[0].message.content.strip()
#             if raw.startswith('```'):
#                 raw = raw.split('```')[1]
#                 if raw.startswith('json'):
#                     raw = raw[4:]
#                 raw = raw.strip()
#             s = raw.find('[')
#             e = raw.rfind(']') + 1
#             if s == -1 or e == 0:
#                 return []
#             parsed = json.loads(raw[s:e])
#             if isinstance(parsed, list) and parsed:
#                 return parsed
#         except Exception:
#             pass
#     return []


# def _build_base(q_type, q, mod_num, mod_name, unit_name, valid_blooms, valid_diff, **extra):
#     """Build the standard question dict with common fields."""
#     bl   = str(q.get('blooms_level', 'remember')).strip().lower()
#     diff = str(q.get('difficulty',   'beginner')).strip().lower()
#     return {
#         'q_type':        q_type,
#         'module_number': mod_num,
#         'module_name':   mod_name,
#         'unit_name':     unit_name,
#         'blooms_level':  bl   if bl   in valid_blooms else 'remember',
#         'difficulty':    diff if diff in valid_diff   else 'beginner',
#         'option_a': '', 'option_b': '', 'option_c': '', 'option_d': '',
#         'correct_answer': '', 'answer_text': '',
#         'buggy_code': '', 'rearrange_items': '', 'explanation': '',
#         **extra,
#     }


# def _collect_questions(client, q_type, target, context_hint, subject,
#                        blooms_hint, mod_num, mod_name, unit_name,
#                        valid_blooms, valid_diff, seen_questions,
#                        max_attempts=1):
#     """
#     Generate `target` unique questions of `q_type` for a single unit.
#     Single-shot by default (max_attempts=1) for speed; raise max_attempts
#     if you need to backfill duplicates at the cost of latency.
#     """
#     buf = []

#     for attempt in range(max_attempts):
#         need = target - len(buf)
#         if need <= 0:
#             break

#         batch = need
#         temp  = round(0.65 + attempt * 0.07, 2)
#         tok   = 1500 if q_type in ('debug', 'rearrange') else 1200

#         if q_type == 'mcq':
#             prompt = f"""Generate exactly {batch} UNIQUE programming MCQ questions for:
# {context_hint}

# Rules:
# - Each question MUST include a real code snippet
# - 4 options (A/B/C/D), exactly one correct answer
# - All {batch} questions must be completely different from each other
# {blooms_hint}

# Return ONLY a JSON array of exactly {batch} objects:
# [{{"question":"...","options":["A. ...","B. ...","C. ...","D. ..."],"correct":"A","explanation":"...","blooms_level":"remember","difficulty":"beginner"}}]"""

#         elif q_type == 'short':
#             prompt = f"""Generate exactly {batch} UNIQUE programming short-answer questions for:
# {context_hint}

# Rules:
# - Each question shows a code snippet OR asks to write 3-5 lines of code
# - All {batch} questions must be completely different
# {blooms_hint}

# Return ONLY a JSON array of exactly {batch} objects:
# [{{"question":"...","answer":"...","blooms_level":"understand","difficulty":"intermediate"}}]"""

#         elif q_type == 'debug':
#             prompt = f"""Generate exactly {batch} UNIQUE debugging questions for:
# {context_hint}

# Rules:
# - Each question shows a SHORT buggy code snippet (max 8 lines) with a real {subject} bug
# - 4 options (A/B/C/D) identifying the bug
# - All {batch} buggy_code snippets must be completely different
# {blooms_hint}

# Return ONLY a JSON array of exactly {batch} objects:
# [{{"question":"Find the bug:","buggy_code":"...","options":["A. ...","B. ...","C. ...","D. ..."],"correct":"A","explanation":"...","blooms_level":"analyze","difficulty":"intermediate"}}]"""

#         elif q_type == 'fill':
#             prompt = f"""Generate exactly {batch} UNIQUE fill-in-the-blank questions for:
# {context_hint}

# Rules:
# - Each question shows a code snippet with exactly ONE blank (___)
# - The answer field contains only the missing keyword/value
# - All {batch} questions must be completely different
# {blooms_hint}

# Return ONLY a JSON array of exactly {batch} objects:
# [{{"question":"Complete the code:```code with ___```","answer":"missing_word","blooms_level":"remember","difficulty":"beginner"}}]"""

#         elif q_type == 'rearrange':
#             prompt = f"""Generate exactly {batch} UNIQUE code-rearranging questions for:
# {context_hint}

# Rules:
# - Each question gives 4-5 shuffled lines of real working {subject} code
# - items: shuffled lines shown to the student
# - correct_order: the same lines in the correct sequence
# - All {batch} code snippets must be completely different
# {blooms_hint}

# Return ONLY a JSON array of exactly {batch} objects:
# [{{"question":"Arrange these lines in the correct order:","items":["line_c","line_a","line_b"],"correct_order":["line_a","line_b","line_c"],"blooms_level":"apply","difficulty":"intermediate"}}]"""

#         else:
#             break

#         raw_list = _call_openai(client, prompt, temp=temp, max_tok=tok)

#         for q in raw_list:
#             if len(buf) >= target:
#                 break

#             if q_type == 'mcq':
#                 opts = q.get('options', [])
#                 qd = _build_base('mcq', q, mod_num, mod_name, unit_name,
#                                   valid_blooms, valid_diff,
#                                   question=q.get('question', ''),
#                                   option_a=opts[0] if len(opts) > 0 else '',
#                                   option_b=opts[1] if len(opts) > 1 else '',
#                                   option_c=opts[2] if len(opts) > 2 else '',
#                                   option_d=opts[3] if len(opts) > 3 else '',
#                                   correct_answer=q.get('correct', ''),
#                                   explanation=q.get('explanation', ''))
#                 key = qd['question'].strip().lower()

#             elif q_type == 'short':
#                 qd = _build_base('short', q, mod_num, mod_name, unit_name,
#                                   valid_blooms, valid_diff,
#                                   question=q.get('question', ''),
#                                   answer_text=q.get('answer', ''),
#                                   explanation=q.get('explanation', ''))
#                 key = qd['question'].strip().lower()

#             elif q_type == 'debug':
#                 opts = q.get('options', [])
#                 qd = _build_base('debug', q, mod_num, mod_name, unit_name,
#                                   valid_blooms, valid_diff,
#                                   question=q.get('question', 'Find the bug:'),
#                                   option_a=opts[0] if len(opts) > 0 else '',
#                                   option_b=opts[1] if len(opts) > 1 else '',
#                                   option_c=opts[2] if len(opts) > 2 else '',
#                                   option_d=opts[3] if len(opts) > 3 else '',
#                                   correct_answer=q.get('correct', ''),
#                                   buggy_code=q.get('buggy_code', ''),
#                                   explanation=q.get('explanation', ''))
#                 key = (qd['buggy_code'] or qd['question']).strip().lower()

#             elif q_type == 'fill':
#                 qd = _build_base('fill', q, mod_num, mod_name, unit_name,
#                                   valid_blooms, valid_diff,
#                                   question=q.get('question', ''),
#                                   answer_text=q.get('answer', ''),
#                                   explanation=q.get('explanation', ''))
#                 key = qd['question'].strip().lower()

#             elif q_type == 'rearrange':
#                 items = q.get('items', [])
#                 corr  = q.get('correct_order', [])
#                 qd = _build_base('rearrange', q, mod_num, mod_name, unit_name,
#                                   valid_blooms, valid_diff,
#                                   question=q.get('question', 'Arrange these lines in the correct order:'),
#                                   answer_text=json.dumps(corr),
#                                   rearrange_items=json.dumps(items),
#                                   explanation=q.get('explanation', ''))
#                 key = str(json.loads(qd['rearrange_items'] or '[]')).lower()

#             else:
#                 continue

#             key = key[:120]
#             if key and key not in seen_questions:
#                 seen_questions.add(key)
#                 buf.append(qd)

#     return buf


# def _generate_questions(pdf_text: str, subject: str) -> list:
#     """
#     Step 1: Extract module/unit structure from the PDF text.
#     Step 2: For each unit, generate MCQ, short, debug, fill, rearrange questions
#             in full parallel, with Bloom's taxonomy levels and difficulty spread.
#     Returns a flat list of question dicts, each carrying module_number, module_name, unit_name.
#     """
#     client  = OpenAI(api_key=OPENAI_API_KEY)
#     content = pdf_text[:3000]

#     VALID_BLOOMS = {'remember', 'understand', 'apply', 'analyze', 'evaluate', 'create'}
#     VALID_DIFF   = {'beginner', 'intermediate', 'advanced'}

#     BLOOMS_HINT = (
#         '"blooms_level": one of remember|understand|apply|analyze|evaluate|create. '
#         '"difficulty": one of beginner|intermediate|advanced. '
#         'Spread questions across all Bloom\'s levels and all difficulty levels.'
#     )

#     # â”€â”€ Step 1: Extract module â†’ unit structure â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
#     struct_prompt = f"""You are analyzing a study material PDF for the subject "{subject}".
# Extract the complete module and unit structure from the text below.

# Return ONLY a valid JSON array, no extra text:
# [
#   {{
#     "module_number": "1",
#     "module_name": "Module Name",
#     "units": [
#       {{"unit_name": "Unit 1: Topic Name"}},
#       {{"unit_name": "Unit 2: Another Topic"}}
#     ]
#   }}
# ]

# If the text has no explicit module/unit headings, infer logical groupings.
# Return at least 1 module with at least 1 unit.

# PDF TEXT:
# {content}"""

#     modules = []
#     try:
#         resp = client.chat.completions.create(
#             model=OPENAI_MODEL,
#             messages=[{"role": "user", "content": struct_prompt}],
#             temperature=0.3,
#             max_tokens=600,
#         )
#         raw = resp.choices[0].message.content.strip()
#         if raw.startswith('```'):
#             raw = raw.split('```')[1]
#             if raw.startswith('json'):
#                 raw = raw[4:]
#             raw = raw.strip()
#         s = raw.find('[')
#         e = raw.rfind(']') + 1
#         if s != -1 and e > 0:
#             modules = json.loads(raw[s:e])
#     except Exception:
#         pass

#     if not modules:
#         modules = [{
#             "module_number": "1",
#             "module_name": subject,
#             "units": [{"unit_name": "Unit 1: Core Concepts"}]
#         }]

#     # â”€â”€ Step 2: Build every (module, unit, q_type) task up front â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
#     TARGET = 5  # generate 5 questions for each question type
#     tasks  = []

#     for mod in modules:
#         mod_num  = str(mod.get('module_number', '1'))
#         mod_name = mod.get('module_name', 'Module')
#         units    = mod.get('units', []) or [{"unit_name": "Unit 1"}]

#         for unit in units:
#             unit_name = unit.get('unit_name', 'Unit')
#             context_hint = (
#                 f'Subject: "{subject}"'
#                 f'Module {mod_num}: {mod_name}'
#                 f'Unit: {unit_name}'
#                 f'PDF excerpt:{content[:1500]}'
#             )
#             seen_questions = set()  # shared per unit across its 5 question types

#             for q_type in ('mcq', 'short', 'debug', 'fill', 'rearrange'):
#                 tasks.append(dict(
#                     client=client,
#                     q_type=q_type,
#                     target=TARGET,
#                     context_hint=context_hint,
#                     subject=subject,
#                     blooms_hint=BLOOMS_HINT,
#                     mod_num=mod_num,
#                     mod_name=mod_name,
#                     unit_name=unit_name,
#                     valid_blooms=VALID_BLOOMS,
#                     valid_diff=VALID_DIFF,
#                     seen_questions=seen_questions,
#                 ))

#     # â”€â”€ Step 3: Fire every task at once â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
#     all_questions = []
#     with ThreadPoolExecutor(max_workers=max(len(tasks), 1)) as executor:
#         futures = {executor.submit(_collect_questions, **kw): kw for kw in tasks}
#         for future in as_completed(futures):
#             kw = futures[future]
#             try:
#                 all_questions.extend(future.result())
#             except Exception as e:
#                 print(f"Question generation failed for "
#                       f"module {kw['mod_num']} / unit {kw['unit_name']} / type {kw['q_type']}: {e}")

#     return all_questions


    # â”€â”€â”€ Upload & AI Question Generation â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
import json
import os
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from openai import OpenAI
from pypdf import PdfReader


OPENAI_API_KEY = os.environ.get('OPENAI_API_KEY', '')
OPENAI_MODEL   = "gpt-4o-mini"

SEMESTER_SUBJECTS = {
    '1': ['Fundamentals of Computers and Computational Thinking'],
    '2': ['Fundamentals of Programming (C Language)'],
    '3': ['Data Structures and Algorithm'],
    '4': ['Python Programming'],
    '5': ['Object Oriented Programming (Java)', 'Full Stack Web Development'],
    '6': ['Introduction to Artificial Intelligence and Machine Learning'],
}


# Cap concurrent OpenAI calls so we don't blow through rate limits.
# 10 matches the ThreadPoolExecutor max_workers cap in _generate_questions.
_API_SEMAPHORE = threading.Semaphore(10)


def _read_pdf(file_obj) -> str:
    reader = PdfReader(file_obj)
    text = ""
    for page in reader.pages:
        t = page.extract_text()
        if t:
            text += t 
    return text.strip()


def _call_openai(client, prompt_text, temp=0.75, max_tok=2500):
    """
    Call OpenAI API with retry + exponential backoff.
    Retries up to 4 times on rate-limit / server errors before giving up.
    """
    import time
    MAX_RETRIES = 4
    for attempt in range(MAX_RETRIES):
        with _API_SEMAPHORE:
            try:
                r = client.chat.completions.create(
                    model=OPENAI_MODEL,
                    messages=[{"role": "user", "content": prompt_text}],
                    temperature=temp,
                    max_tokens=max_tok,
                )
                raw = r.choices[0].message.content.strip()

                # Strip ONLY the outermost markdown code fence (```json ... ```)
                # by finding the first '[' and last ']' directly â€” do NOT split on
                # ``` because the JSON strings themselves may contain code fences.
                s = raw.find('[')
                e = raw.rfind(']') + 1
                if s == -1 or e == 0:
                    print(f"[_call_openai] No JSON array found (attempt {attempt+1}). Raw[:200]: {raw[:200]}")
                    break  # Not retryable
                json_str = raw[s:e]
                parsed = json.loads(json_str)
                if isinstance(parsed, list) and parsed:
                    return parsed
                print(f"[_call_openai] Parsed empty list (attempt {attempt+1}).")
                break
            except json.JSONDecodeError as exc:
                print(f"[_call_openai] JSON parse error (attempt {attempt+1}): {exc}. Raw[s:s+300]: {raw[s:s+300] if 's' in dir() else '?'}")
                break  # Truncated / malformed â€” handled by _collect_questions retry
            except Exception as exc:
                err_str = str(exc).lower()
                if any(x in err_str for x in ('rate_limit', 'rate limit', '429', '500', '502', '503', 'timeout', 'connection')):
                    wait = 2 ** attempt  # 1s, 2s, 4s, 8s
                    print(f"[_call_openai] Retryable error (attempt {attempt+1}): {exc}. Waiting {wait}s...")
                    time.sleep(wait)
                    continue
                print(f"[_call_openai] Non-retryable error (attempt {attempt+1}): {exc}")
                break
    return []


def _normalize_correct_letter(raw: str, opts: list) -> str:
    """
    Normalize the AI's 'correct' field to a single uppercase letter A/B/C/D.

    The AI sometimes returns:
      "A"  "a"  "A."  "A)"  "A. 30"  "Option A"  "option a"
    We also cross-check: if the raw value looks like the full option text,
    find which option index it matches and return that letter.
    """
    if not raw:
        return ''
    raw = raw.strip()

    # Direct single-letter match (most common case)
    if raw.upper() in ('A', 'B', 'C', 'D'):
        return raw.upper()

    # Letter followed by punctuation: "A." "A)" "A:" "A -"
    if len(raw) >= 2 and raw[0].upper() in ('A', 'B', 'C', 'D') and not raw[1].isalpha():
        return raw[0].upper()

    # "Option A", "option b", "Choice C" etc.
    import re
    m = re.search(r'\b([A-Da-d])\b', raw)
    if m:
        return m.group(1).upper()

    # Full-text match: AI returned the option text instead of the letter
    raw_lower = raw.lower().strip()
    for i, opt in enumerate(opts):
        if opt and raw_lower == opt.lower().strip():
            return ['A', 'B', 'C', 'D'][i]
        # Also try stripping leading "A. " / "A) " prefix from options
        opt_clean = re.sub(r'^[a-dA-D][.)]\s*', '', opt).strip().lower()
        if opt_clean and raw_lower == opt_clean:
            return ['A', 'B', 'C', 'D'][i]

    # If nothing matched, return whatever we have uppercased (best effort)
    return raw.upper()


def _build_base(q_type, q, mod_num, mod_name, unit_name, valid_blooms, valid_diff, **extra):
    """Build the standard question dict with common fields."""
    bl   = str(q.get('blooms_level', 'remember')).strip().lower()
    diff = str(q.get('difficulty',   'beginner')).strip().lower()
    return {
        'q_type':        q_type,
        'module_number': mod_num,
        'module_name':   mod_name,
        'unit_name':     unit_name,
        'blooms_level':  bl   if bl   in valid_blooms else 'remember',
        'difficulty':    diff if diff in valid_diff   else 'beginner',
        'option_a': '', 'option_b': '', 'option_c': '', 'option_d': '',
        'correct_answer': '', 'answer_text': '',
        'buggy_code': '', 'rearrange_items': '', 'explanation': '',
        **extra,
    }


def _collect_questions(client, q_type, target, context_hint, subject,
                       blooms_hint, mod_num, mod_name, unit_name,
                       valid_blooms, valid_diff, seen_questions,
                       max_attempts=3):
    """
    Generate `target` unique questions of `q_type` for a single unit.
    Tries up to max_attempts times to reach the target count.
    Rearrange gets extra attempts because its JSON payloads are larger and
    the AI more often returns partial arrays for that type.
    """
    # Rearrange needs more attempts â€” it returns partial JSON more often
    if q_type == 'rearrange':
        max_attempts = max(max_attempts, 6)
    buf = []

    # Token budgets per type â€” MCQ/debug have large code snippets, need more room
    TOK = {
        'mcq':       3000,
        'short':     2000,
        'debug':     3000,
        'rearrange': 3500,
    }

    for attempt in range(max_attempts):
        need = target - len(buf)
        if need <= 0:
            break

        # Cap batch per type â€” MCQ/debug risk JSON truncation with large snippets,
        # so stay at 3. Rearrange/short have smaller payloads, allow up to 5.
        MAX_BATCH = {'mcq': 3, 'debug': 3, 'short': 4, 'rearrange': 5}
        batch = min(need, MAX_BATCH.get(q_type, 3))
        temp  = round(0.65 + attempt * 0.07, 2)
        tok   = TOK.get(q_type, 2500)

        if q_type == 'mcq':
            prompt = f"""Generate exactly {batch} UNIQUE Python MCQ questions for:
{context_hint}

Rules:
- Each question MUST show a short code snippet (max 5 lines)
- 4 options (A/B/C/D), exactly one correct answer
- All {batch} questions must be completely different
{blooms_hint}

IMPORTANT: Return ONLY a raw JSON array â€” no markdown, no code fences, no extra text.
[{{"question":"...","options":["A. ...","B. ...","C. ...","D. ..."],"correct":"A","explanation":"...","blooms_level":"remember","difficulty":"beginner"}}]"""

        elif q_type == 'short':
            prompt = f"""Generate exactly {batch} UNIQUE theory-based short-answer questions for:
{context_hint}

Rules:
- Questions MUST be conceptual and theory-based â€” ask about definitions, explanations, differences, purposes, or how/why something works
- Do NOT include code snippets, code writing, or programming tasks
- Example styles: "What is ...?", "Explain ...", "What is the difference between ... and ...?", "Why is ... used?", "List the advantages of ..."
- Answers should be 2-4 sentences of clear theoretical explanation
- All {batch} questions must be completely different
{blooms_hint}

IMPORTANT: Return ONLY a raw JSON array â€” no markdown, no code fences, no extra text.
[{{"question":"...","answer":"...","blooms_level":"understand","difficulty":"intermediate"}}]"""

        elif q_type == 'debug':
            prompt = f"""Generate exactly {batch} UNIQUE debugging questions for:
{context_hint}

Rules:
- Each buggy_code must be a SHORT snippet (max 6 lines) with one real {subject} bug
- 4 options (A/B/C/D) identifying the bug
- All {batch} buggy_code snippets must be completely different
{blooms_hint}

IMPORTANT: Return ONLY a raw JSON array â€” no markdown, no code fences, no extra text.
[{{"question":"Find the bug:","buggy_code":"...","options":["A. ...","B. ...","C. ...","D. ..."],"correct":"A","explanation":"...","blooms_level":"analyze","difficulty":"intermediate"}}]"""

        elif q_type == 'rearrange':
            prompt = f"""Generate exactly {batch} UNIQUE code-rearranging questions for:
{context_hint}

Rules:
- Each question gives 4-5 shuffled lines of real {subject} code
- "items": the shuffled lines shown to the student (array of strings)
- "correct_order": the SAME lines in the correct executable sequence (array of strings)
- Every question MUST use a completely different code scenario/topic
- The items and correct_order arrays MUST be non-empty
- Do NOT use the same code scenario more than once
{blooms_hint}

IMPORTANT: Return ONLY a raw JSON array â€” no markdown, no code fences, no extra text.
[{{"question":"Arrange these lines in the correct order:","items":["line_c","line_a","line_b","line_d"],"correct_order":["line_a","line_b","line_c","line_d"],"blooms_level":"apply","difficulty":"intermediate"}},{{"question":"Arrange these lines in the correct order:","items":["x=1","print(x)","x+=2","x*=3"],"correct_order":["x=1","x+=2","x*=3","print(x)"],"blooms_level":"apply","difficulty":"beginner"}}]"""

        else:
            break

        raw_list = _call_openai(client, prompt, temp=temp, max_tok=tok)

        for q in raw_list:
            if len(buf) >= target:
                break

            if q_type == 'mcq':
                opts = q.get('options', [])
                qd = _build_base('mcq', q, mod_num, mod_name, unit_name,
                                  valid_blooms, valid_diff,
                                  question=q.get('question', ''),
                                  option_a=opts[0] if len(opts) > 0 else '',
                                  option_b=opts[1] if len(opts) > 1 else '',
                                  option_c=opts[2] if len(opts) > 2 else '',
                                  option_d=opts[3] if len(opts) > 3 else '',
                                  correct_answer=_normalize_correct_letter(q.get('correct', ''), opts),
                                  explanation=q.get('explanation', ''))
                key = qd['question'].strip().lower()

            elif q_type == 'short':
                qd = _build_base('short', q, mod_num, mod_name, unit_name,
                                  valid_blooms, valid_diff,
                                  question=q.get('question', ''),
                                  answer_text=q.get('answer', ''),
                                  explanation=q.get('explanation', ''))
                key = qd['question'].strip().lower()

            elif q_type == 'debug':
                opts = q.get('options', [])
                qd = _build_base('debug', q, mod_num, mod_name, unit_name,
                                  valid_blooms, valid_diff,
                                  question=q.get('question', 'Find the bug:'),
                                  option_a=opts[0] if len(opts) > 0 else '',
                                  option_b=opts[1] if len(opts) > 1 else '',
                                  option_c=opts[2] if len(opts) > 2 else '',
                                  option_d=opts[3] if len(opts) > 3 else '',
                                  correct_answer=_normalize_correct_letter(q.get('correct', ''), opts),
                                  buggy_code=q.get('buggy_code', ''),
                                  explanation=q.get('explanation', ''))
                key = (qd['buggy_code'] or qd['question']).strip().lower()

            elif q_type == 'rearrange':
                items = q.get('items', [])
                corr  = q.get('correct_order', [])
                # Skip silently if both arrays are empty â€” nothing to show
                if not items and not corr:
                    continue
                qd = _build_base('rearrange', q, mod_num, mod_name, unit_name,
                                  valid_blooms, valid_diff,
                                  question=q.get('question', 'Arrange these lines in the correct order:'),
                                  answer_text=json.dumps(corr),
                                  rearrange_items=json.dumps(items),
                                  explanation=q.get('explanation', ''))
                # Key on the correct_order lines joined â€” unique per code scenario
                # Fall back to items if correct_order is empty
                key_source = corr if corr else items
                key = '||'.join(str(x).strip().lower() for x in key_source)

            else:
                continue

            key = key[:120]
            if key and key not in seen_questions:
                seen_questions.add(key)
                buf.append(qd)

    return buf


def _generate_questions(pdf_text: str, subject: str) -> list:
    """
    Step 1: Extract module/unit structure from the PDF text.
    Step 2: For each unit, generate MCQ, short, debug, fill, rearrange questions
            in full parallel, with Bloom's taxonomy levels and difficulty spread.
    Returns a flat list of question dicts, each carrying module_number, module_name, unit_name.
    """
    client  = OpenAI(api_key=OPENAI_API_KEY)
    content = pdf_text[:3000]

    VALID_BLOOMS = {'remember', 'understand', 'apply', 'analyze', 'evaluate', 'create'}
    VALID_DIFF   = {'beginner', 'intermediate', 'advanced'}

    BLOOMS_HINT = (
        '"blooms_level": one of remember|understand|apply|analyze|evaluate|create. '
        '"difficulty": one of beginner|intermediate|advanced. '
        'Spread questions across all Bloom\'s levels and all difficulty levels.'
    )

    # â”€â”€ Step 1: Extract module â†’ unit structure â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    struct_prompt = f"""You are analyzing a study material PDF for the subject "{subject}".
Extract the complete module and unit structure from the text below.

Return ONLY a valid JSON array, no extra text:
[
  {{
    "module_number": "1",
    "module_name": "Module Name",
    "units": [
      {{"unit_name": "Unit 1: Topic Name"}},
      {{"unit_name": "Unit 2: Another Topic"}}
    ]
  }}
]

If the text has no explicit module/unit headings, infer logical groupings.
Return at least 1 module with at least 1 unit.

PDF TEXT:
{content}"""

    modules = []
    try:
        resp = client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=[{"role": "user", "content": struct_prompt}],
            temperature=0.3,
            max_tokens=600,
        )
        raw = resp.choices[0].message.content.strip()
        if raw.startswith('```'):
            raw = raw.split('```')[1]
            if raw.startswith('json'):
                raw = raw[4:]
            raw = raw.strip()
        s = raw.find('[')
        e = raw.rfind(']') + 1
        if s != -1 and e > 0:
            modules = json.loads(raw[s:e])
    except Exception:
        pass

    if not modules:
        modules = [{
            "module_number": "1",
            "module_name": subject,
            "units": [{"unit_name": "Unit 1: Core Concepts"}]
        }]

    # â”€â”€ Step 2: Build every (module, unit, q_type) task up front â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    TARGET = 10 # generate 10 questions for each question type
    tasks  = []

    for mod in modules:
        mod_num  = str(mod.get('module_number', '1'))
        mod_name = mod.get('module_name', 'Module')
        units    = mod.get('units', []) or [{"unit_name": "Unit 1"}]

        for unit in units:
            unit_name = unit.get('unit_name', 'Unit')
            context_hint = (
                f'Subject: "{subject}"'
                f'Module {mod_num}: {mod_name}'
                f'Unit: {unit_name}'
                f'PDF excerpt:{content[:1500]}'
            )

            for q_type in ('mcq', 'short', 'debug', 'rearrange'):
                # Each (unit, q_type) gets its OWN dedup set so question types
                # never block each other â€” sharing one set across types was
                # causing later types to be silently skipped.
                tasks.append(dict(
                    client=client,
                    q_type=q_type,
                    target=TARGET,
                    context_hint=context_hint,
                    subject=subject,
                    blooms_hint=BLOOMS_HINT,
                    mod_num=mod_num,
                    mod_name=mod_name,
                    unit_name=unit_name,
                    valid_blooms=VALID_BLOOMS,
                    valid_diff=VALID_DIFF,
                    seen_questions=set(),  # isolated per (unit, q_type) â€” no cross-type collisions
                ))

    # â”€â”€ Step 3: Fire tasks with bounded concurrency â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    # Cap at 10 workers â€” firing all tasks at once (40+) triggers rate limits
    # on gpt-4o-mini, causing silent empty responses for most question types.
    all_questions = []
    MAX_WORKERS = 10
    with ThreadPoolExecutor(max_workers=min(len(tasks), MAX_WORKERS)) as executor:
        futures = {executor.submit(_collect_questions, **kw): kw for kw in tasks}
        for future in as_completed(futures):
            kw = futures[future]
            try:
                all_questions.extend(future.result())
            except Exception as e:
                print(f"Question generation failed for "
                      f"module {kw['mod_num']} / unit {kw['unit_name']} / type {kw['q_type']}: {e}")

    return all_questions




def test_subjects(request):
    email = request.session.get('email')
    if not email:
        return HttpResponse("<script>alert('Please login first');window.location.href='/login/';</script>")
    try:
        student = register.objects.get(email=email)
    except register.DoesNotExist:
        return HttpResponse("<script>alert('User not found');window.location.href='/login/';</script>")
    uploads = TeacherUpload.objects.filter(
        teacher__university=student.university,
        semester=student.semester
    ).values('subject').distinct()
    subjects = [u['subject'] for u in uploads]
    return render(request, 'test_subjects.html', {'student': student, 'subjects': subjects})


# â”€â”€â”€ Quiz helpers â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

def _get_latest_upload(student, subject):
    return TeacherUpload.objects.filter(
        teacher__university=student.university,
        semester=student.semester,
        subject=subject,
    ).order_by('-uploaded_at').first()


def _get_all_uploads(student, subject):
    """All uploads for the student's university+semester+subject, newest first."""
    return TeacherUpload.objects.filter(
        teacher__university=student.university,
        semester=student.semester,
        subject=subject,
    ).order_by('-uploaded_at')



def _get_upload_for_module(student, subject, module_number):
    """
    Returns the most recent upload containing questions for the given module_number.
    Single query: finds the latest upload_id that has a question for this module.
    """
    result = (
        GeneratedQuestion.objects
        .filter(
            upload__teacher__university=student.university,
            upload__semester=student.semester,
            upload__subject=subject,
            module_number=module_number,
        )
        .select_related('upload')
        .order_by('-upload__uploaded_at')
        .values('upload_id', 'upload__uploaded_at')
        .first()
    )
    if not result:
        return None
    from ai_twinapp.models import TeacherUpload
    try:
        return TeacherUpload.objects.get(id=result['upload_id'])
    except Exception:
        return None



def _unique_qs_for_unit(upload, q_type, module_number, unit_name):
    """Deduplicated questions for a module+unit+type from a single upload."""
    raw = GeneratedQuestion.objects.filter(
        upload=upload, question_type=q_type,
        module_number=module_number, unit_name=unit_name,
    ).order_by('id')
    seen, result = set(), []
    for q in raw:
        key = (q.buggy_code if q_type == 'debug' else
               q.rearrange_items if q_type == 'rearrange' else q.question).strip().lower()
        if key and key not in seen:
            seen.add(key); result.append(q)
    return result


def test_modules(request):
    email = request.session.get('email')
    if not email:
        return HttpResponse("<script>alert('Please login first');window.location.href='/login/';</script>")
    try:
        student = register.objects.get(email=email)
    except register.DoesNotExist:
        return HttpResponse("<script>alert('User not found');window.location.href='/login/';</script>")
    subject = request.GET.get('subject', '').strip()
    if not subject:
        return redirect('test_subjects')

    all_uploads = _get_all_uploads(student, subject)
    if not all_uploads.exists():
        return redirect('test_subjects')

    # Collect every unique module_number across ALL uploads (so no module is missed),
    # but for each module track only the most recent upload that contains it.
    # The module_name comes from that most recent upload.
    module_latest = {}   # module_number â†’ (module_name, uploaded_at)
    for row in (GeneratedQuestion.objects
                .filter(upload__in=all_uploads)
                .select_related('upload')
                .values('module_number', 'module_name', 'upload__uploaded_at')
                .distinct()
                .order_by('module_number', '-upload__uploaded_at')):
        mn = row['module_number']
        if mn not in module_latest:
            # first hit is already the most recent because of ordering
            module_latest[mn] = row['module_name'].replace('\\n', ' ').replace('\n', ' ').strip()

    modules_list = [
        {'module_number': mn, 'module_name': name}
        for mn, name in sorted(module_latest.items(), key=lambda x: x[0])
    ]
    return render(request, 'test_modules.html', {
        'student': student, 'subject': subject, 'modules_list': modules_list,
    })


def test_units(request):
    email = request.session.get('email')
    if not email:
        return HttpResponse("<script>alert('Please login first');window.location.href='/login/';</script>")
    try:
        student = register.objects.get(email=email)
    except register.DoesNotExist:
        return HttpResponse("<script>alert('User not found');window.location.href='/login/';</script>")
    subject       = request.GET.get('subject', '').strip()
    module_number = request.GET.get('module', '').strip()
    if not subject or not module_number:
        return redirect('test_subjects')

    # Most recent upload that actually contains this module
    upload = _get_upload_for_module(student, subject, module_number)
    if not upload:
        return redirect('test_subjects')

    module_name = GeneratedQuestion.objects.filter(
        upload=upload, module_number=module_number
    ).values_list('module_name', flat=True).first() or ''
    module_name = module_name.replace('\\n', ' ').replace('\n', ' ').strip()
    # Fetch unit names ordered by first appearance (id) to match PDF order,
    # then deduplicate while preserving that order in Python.
    raw_units = (GeneratedQuestion.objects.filter(
        upload=upload, module_number=module_number
    ).order_by('id').values_list('unit_name', flat=True))
    seen_units = set()
    units = []
    for u in raw_units:
        u_clean = u.replace('\\n', ' ').replace('\n', ' ').strip()
        if u_clean not in seen_units:
            seen_units.add(u_clean)
            units.append(u_clean)
    return render(request, 'test_units.html', {
        'student': student, 'subject': subject,
        'module_number': module_number, 'module_name': module_name, 'units': units,
    })


# â”€â”€â”€ Student Quiz Flow â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

def test_question_types(request):
    email = request.session.get('email')
    if not email:
        return HttpResponse("<script>alert('Please login first');window.location.href='/login/';</script>")
    try:
        student = register.objects.get(email=email)
    except register.DoesNotExist:
        return HttpResponse("<script>alert('User not found');window.location.href='/login/';</script>")
    subject       = request.GET.get('subject', '').strip()
    module_number = request.GET.get('module', '').strip()
    unit_name     = request.GET.get('unit', '').strip()
    if not subject:
        return redirect('test_subjects')

    # Use the most recent upload that has this module
    upload = _get_upload_for_module(student, subject, module_number) if module_number else _get_latest_upload(student, subject)

    counts = {}
    for code, _ in GeneratedQuestion.QUESTION_TYPES:
        if upload and module_number and unit_name:
            counts[code] = len(_unique_qs_for_unit(upload, code, module_number, unit_name))
        elif upload:
            raw = GeneratedQuestion.objects.filter(
                upload=upload, question_type=code
            ).values_list('question', 'buggy_code', 'rearrange_items')
            seen = set()
            for question, buggy_code, rearrange_items in raw:
                key = (buggy_code if code == 'debug' else
                       rearrange_items if code == 'rearrange' else question).strip().lower()
                if key: seen.add(key)
            counts[code] = len(seen)
        else:
            counts[code] = 0

    module_name = ''
    if upload and module_number:
        module_name = GeneratedQuestion.objects.filter(
            upload=upload, module_number=module_number
        ).values_list('module_name', flat=True).first() or ''

    return render(request, 'test_question_types.html', {
        'student': student, 'subject': subject,
        'module_number': module_number, 'module_name': module_name,
        'unit_name': unit_name, 'counts': counts,
    })


def test_level_select(request):
    email = request.session.get('email')
    if not email:
        return HttpResponse("<script>alert('Please login first');window.location.href='/login/';</script>")
    try:
        student = register.objects.get(email=email)
    except register.DoesNotExist:
        return HttpResponse("<script>alert('User not found');window.location.href='/login/';</script>")
    subject       = request.GET.get('subject', '').strip()
    q_type        = request.GET.get('type', '').strip()
    module_number = request.GET.get('module', '').strip()
    unit_name     = request.GET.get('unit', '').strip()
    if not subject or not q_type:
        return redirect('test_subjects')
    type_label   = dict(GeneratedQuestion.QUESTION_TYPES).get(q_type, q_type)
    progress_key = f'quiz_done_{subject}_{module_number}_{unit_name}_{q_type}'
    done_levels  = request.session.get(progress_key, [])

    # Use the most recent upload that contains this module
    upload = _get_upload_for_module(student, subject, module_number) if module_number else _get_latest_upload(student, subject)

    if upload and module_number and unit_name:
        unique_qs = _unique_qs_for_unit(upload, q_type, module_number, unit_name)
    elif upload:
        raw = GeneratedQuestion.objects.filter(
            upload=upload, question_type=q_type
        ).order_by('id')
        seen, unique_qs = set(), []
        for q in raw:
            key = (q.buggy_code if q_type == 'debug' else
                   q.rearrange_items if q_type == 'rearrange' else q.question).strip().lower()
            if key and key not in seen:
                seen.add(key); unique_qs.append(q)
    else:
        unique_qs = []

    total_count = len(unique_qs)
    per_level   = total_count // 3 if total_count >= 3 else total_count
    module_name = ''
    if upload and module_number:
        module_name = GeneratedQuestion.objects.filter(
            upload=upload, module_number=module_number
        ).values_list('module_name', flat=True).first() or ''
    paused_levels = {}
    for lvl in [1, 2, 3]:
        try:
            ps = QuizPauseState.objects.get(
                student=student, subject=subject,
                module_number=module_number, unit_name=unit_name,
                question_type=q_type, level=lvl,
            )
            paused_levels[lvl] = ps.current_idx
        except QuizPauseState.DoesNotExist:
            pass
    all_complete = all(lvl in done_levels for lvl in [1, 2, 3])
    total_score, total_possible = 0, 0
    if all_complete:
        perfs = StudentPerformance.objects.filter(
            student=student, subject=subject,
            module_number=module_number, unit_name=unit_name,
            question_type=q_type, level__in=[1, 2, 3],
        ).order_by('level', 'attempted_at')
        seen_lvls = set()
        for p in perfs:
            if p.level not in seen_lvls:
                seen_lvls.add(p.level)
                total_score    += p.score
                total_possible += p.total
    return render(request, 'test_level_select.html', {
        'student': student, 'subject': subject,
        'q_type': q_type, 'type_label': type_label,
        'module_number': module_number, 'module_name': module_name,
        'unit_name': unit_name, 'per_level': per_level,
        'level1_done': 1 in done_levels,
        'level2_done': 2 in done_levels,
        'level3_done': 3 in done_levels,
        'paused_levels': paused_levels,
        'all_complete': all_complete,
        'total_score': total_score, 'total_possible': total_possible,
    })


def test_quiz(request):
    email = request.session.get('email')
    if not email:
        return HttpResponse("<script>alert('Please login first');window.location.href='/login/';</script>")
    try:
        student = register.objects.get(email=email)
    except register.DoesNotExist:
        return HttpResponse("<script>alert('User not found');window.location.href='/login/';</script>")
    subject       = request.GET.get('subject', '').strip()
    q_type        = request.GET.get('type', '').strip()
    level         = int(request.GET.get('level', 1))
    module_number = request.GET.get('module', '').strip()
    unit_name     = request.GET.get('unit', '').strip()
    if not subject or not q_type or level not in (1, 2, 3):
        return redirect('test_subjects')
    type_label = dict(GeneratedQuestion.QUESTION_TYPES).get(q_type, q_type)

    # Use the most recent upload that contains this module
    upload = _get_upload_for_module(student, subject, module_number) if module_number else _get_latest_upload(student, subject)
    if not upload:
        return redirect('test_subjects')

    if module_number and unit_name:
        unique_qs = _unique_qs_for_unit(upload, q_type, module_number, unit_name)
    else:
        raw = GeneratedQuestion.objects.filter(
            upload=upload, question_type=q_type
        ).order_by('id')
        seen, unique_qs = set(), []
        for q in raw:
            key = (q.buggy_code if q_type == 'debug' else
                   q.rearrange_items if q_type == 'rearrange' else q.question).strip().lower()
            if key and key not in seen:
                seen.add(key); unique_qs.append(q)

    total_all = len(unique_qs)
    per_level = total_all // 3 if total_all >= 3 else total_all
    start    = (level - 1) * per_level
    level_qs = unique_qs[start:] if level == 3 else unique_qs[start:start + per_level]
    module_name = GeneratedQuestion.objects.filter(
        upload=upload, module_number=module_number
    ).values_list('module_name', flat=True).first() or ''

    def q_to_dict(q):
        # Per-question total marks based on type + difficulty
        if q.question_type == 'short':
            tmarks = {'beginner': 2, 'intermediate': 3, 'advanced': 5}.get(q.difficulty, 3)
        elif q.question_type == 'rearrange':
            # marks = number of items to arrange (3â€“5), fallback 4
            try:
                import json as _json
                n = len(_json.loads(q.rearrange_items or '[]'))
                tmarks = max(3, min(5, n))
            except Exception:
                tmarks = 4
        else:
            tmarks = 1   # mcq, debug stay at 1 mark (binary)

        def clean(text):
            """Strip literal \\n and real newlines from DB text fields."""
            if not text:
                return text
            return text.replace('\\n', ' ').replace('\n', ' ').strip()

        return {
            'question':  clean(q.question),
            'option_a':  clean(q.option_a),
            'option_b':  clean(q.option_b),
            'option_c':  clean(q.option_c),
            'option_d':  clean(q.option_d),
            # Normalize correct_answer at serve time so old DB records with
            # "A. text" or full option text are fixed before reaching the JS.
            'correct_answer': _normalize_correct_letter(
                q.correct_answer,
                [q.option_a, q.option_b, q.option_c, q.option_d]
            ) if q.question_type in ('mcq', 'debug') else q.correct_answer,
            'answer_text':    clean(q.answer_text),
            'buggy_code':     q.buggy_code,        # keep as-is; displayed in <pre>
            'rearrange_items': q.rearrange_items,  # JSON array â€” cleaned in JS
            'explanation':    clean(q.explanation),
            'blooms_level':   q.blooms_level,
            'difficulty':     q.difficulty,
            'total_marks':    tmarks,
        }
    questions_json   = json.dumps([q_to_dict(q) for q in level_qs])
    pause_state_json = 'null'
    try:
        ps = QuizPauseState.objects.get(
            student=student, subject=subject,
            module_number=module_number, unit_name=unit_name,
            question_type=q_type, level=level,
        )
        pause_state_json = json.dumps({
            'current_idx':  ps.current_idx,
            'score':        ps.score,
            'time_elapsed': ps.time_elapsed,
            'answer_log':   json.loads(ps.answer_log),
        })
    except QuizPauseState.DoesNotExist:
        pass
    # 5 min for short, 2 min for rearrange, 1 min for others
    q_time = 300 if q_type == 'short' else 120 if q_type == 'rearrange' else 60
    return render(request, 'test_quiz.html', {
        'student': student, 'subject': subject,
        'q_type': q_type, 'type_label': type_label,
        'level': level, 'total': len(level_qs),
        'module_number': module_number, 'module_name': module_name,
        'unit_name': unit_name,
        'questions_json': questions_json,
        'pause_state_json': pause_state_json,
        'q_time': q_time,
    })


@csrf_exempt
def test_pause_quiz(request):
    if request.method != 'POST':
        return JsonResponse({'ok': False})
    try:
        data          = json.loads(request.body)
        subject       = data.get('subject', '').strip()
        q_type        = data.get('q_type', '').strip()
        level         = int(data.get('level', 1))
        module_number = data.get('module_number', '').strip()
        unit_name     = data.get('unit_name', '').strip()
        action        = data.get('action', 'pause')
    except Exception:
        return JsonResponse({'ok': False})
    email = request.session.get('email')
    if not email:
        return JsonResponse({'ok': False})
    try:
        student = register.objects.get(email=email)
    except register.DoesNotExist:
        return JsonResponse({'ok': False})
    if action == 'clear':
        QuizPauseState.objects.filter(
            student=student, subject=subject,
            module_number=module_number, unit_name=unit_name,
            question_type=q_type, level=level,
        ).delete()
        return JsonResponse({'ok': True})
    try:
        current_idx  = int(data.get('current_idx', 0))
        score        = float(data.get('score', 0))
        time_elapsed = int(data.get('time_elapsed', 0))
        answer_log   = json.dumps(data.get('answer_log', []))
    except Exception:
        return JsonResponse({'ok': False})
    QuizPauseState.objects.update_or_create(
        student=student, subject=subject,
        module_number=module_number, unit_name=unit_name,
        question_type=q_type, level=level,
        defaults={'current_idx': current_idx, 'score': score,
                  'time_elapsed': time_elapsed, 'answer_log': answer_log}
    )
    return JsonResponse({'ok': True})


# â”€â”€ Sentence-transformer model loaded once at module level â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
_ST_MODEL = None

def _get_st_model():
    """Lazy-load the sentence-transformer model so it doesn't block startup."""
    global _ST_MODEL
    if _ST_MODEL is None:
        try:
            from sentence_transformers import SentenceTransformer
            # all-mpnet-base-v2 gives significantly better semantic accuracy
            # than all-MiniLM-L6-v2 for technical/educational short answers
            _ST_MODEL = SentenceTransformer('all-mpnet-base-v2')
        except Exception:
            try:
                from sentence_transformers import SentenceTransformer
                _ST_MODEL = SentenceTransformer('all-MiniLM-L6-v2')
            except Exception:
                _ST_MODEL = None
    return _ST_MODEL


def _keyword_coverage(student_answer: str, expected_answer: str) -> float:
    """
    Compute what fraction of meaningful keywords from the expected answer
    appear in the student answer (recall-based, stopword-filtered).
    Used as a secondary signal alongside cosine similarity.
    """
    STOP = {
        'a','an','the','is','are','was','were','be','been','have','has','had',
        'do','does','did','will','would','could','should','may','might',
        'of','in','on','at','to','for','with','by','from','and','but','or',
        'not','it','its','this','that','i','you','he','she','we','they',
        'what','how','which','when','where','can','also','used','use',
        'as','so','if','then','than','into','out','up','about','more',
    }
    import re
    def tok(t):
        return set(
            w for w in re.sub(r'[^a-z0-9\s]', ' ', t.lower()).split()
            if len(w) > 2 and w not in STOP
        )
    ea = tok(expected_answer)
    sa = tok(student_answer)
    if not ea:
        return 0.0
    return len(ea & sa) / len(ea)


@csrf_exempt
def test_evaluate_answer(request):
    """
    POST /test/evaluate/
    Receives a student short-answer submission, evaluates it using:
      1. Sentence-transformers cosine similarity (semantic match)
      2. OpenAI GPT feedback using the research-recommended prompt
    Returns JSON:
      {
        "evaluation": "Correct | Partially Correct | Incorrect",
        "score": <float>,
        "marks_awarded": <float>,
        "total_marks": <int>,
        "similarity": <float 0-1>,
        "concepts_identified": [...],
        "missing_concepts": [...],
        "misconceptions": [...],
        "knowledge_gap": "...",
        "feedback": "...",
        "improvement_suggestion": "...",
        "improved_answer": "...",
        "model_answer": "..."
      }
    """
    if request.method != 'POST':
        return JsonResponse({'ok': False, 'error': 'POST required'}, status=405)

    try:
        data           = json.loads(request.body)
        question       = data.get('question', '').strip()
        expected_answer = data.get('expected_answer', '').strip()
        student_answer  = data.get('student_answer', '').strip()
        total_marks     = int(data.get('total_marks', 3))
        student_level   = data.get('student_level', 'Intermediate')
        prev_gaps       = data.get('previous_knowledge_gaps', 'None')
        prev_perf       = data.get('previous_performance', 'No previous data')
        key_concepts    = data.get('key_concepts', '')
    except Exception as e:
        return JsonResponse({'ok': False, 'error': str(e)}, status=400)

    if not student_answer:
        return JsonResponse({
            'ok': True,
            'evaluation': 'Incorrect',
            'score': 0,
            'marks_awarded': 0.0,
            'total_marks': total_marks,
            'similarity': 0.0,
            'concepts_identified': [],
            'missing_concepts': [],
            'misconceptions': [],
            'knowledge_gap': 'No answer provided',
            'feedback': 'You did not provide an answer.',
            'improvement_suggestion': 'Try to write at least a partial answer.',
            'improved_answer': expected_answer,
            'model_answer': expected_answer,
        })

    # â”€â”€ Step 1: Semantic similarity via sentence-transformers â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    similarity = 0.0
    st_model = _get_st_model()
    if st_model is not None:
        try:
            from sentence_transformers import util as st_util
            emb1 = st_model.encode(expected_answer, convert_to_tensor=True)
            emb2 = st_model.encode(student_answer,  convert_to_tensor=True)
            similarity = float(st_util.cos_sim(emb1, emb2).item())
            similarity = max(0.0, min(1.0, similarity))
        except Exception:
            similarity = 0.0

    # â”€â”€ Step 2: Keyword coverage â€” fraction of key terms from expected answer
    #    present in the student answer (stopword-filtered recall).
    #    Combined with cosine similarity as a blended score so that short but
    #    accurate answers are not penalised for brevity.
    kw_coverage = _keyword_coverage(student_answer, expected_answer)

    # Fallback to keyword coverage as similarity if sentence_transformers failed
    if similarity == 0.0:
        # Jaccard as secondary fallback
        ea_words = set(expected_answer.lower().split())
        sa_words = set(student_answer.lower().split())
        union = len(ea_words | sa_words)
        jaccard = len(ea_words & sa_words) / union if union else 0.0
        similarity = max(jaccard, kw_coverage * 0.8)

    # Blended score: 70% cosine similarity + 30% keyword coverage.
    # This prevents accurate-but-brief answers from scoring low on cosine
    # (cosine penalises very short answers vs long model answers).
    blended = min(1.0, similarity * 0.70 + kw_coverage * 0.30)

    # â”€â”€ Step 3: Determine marks from blended score â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    # Thresholds tuned for technical short answers:
    #   >= 0.60 â†’ full marks  (was 0.75 â€” too strict for short correct answers)
    #   >= 0.40 â†’ 75%         (was 0.50)
    #   >= 0.25 â†’ 50%         (was 0.30)
    #   >= 0.10 â†’ 25%
    #   <  0.10 â†’ 0
    if blended >= 0.60:
        marks_awarded = float(total_marks)
        sim_evaluation = 'Correct'
    elif blended >= 0.40:
        marks_awarded = round(total_marks * 0.75, 2)
        sim_evaluation = 'Partially Correct'
    elif blended >= 0.25:
        marks_awarded = round(total_marks * 0.50, 2)
        sim_evaluation = 'Partially Correct'
    else:
        marks_awarded = 0.0
        sim_evaluation = 'Incorrect'

    # Use blended as the reported similarity so the UI bar is meaningful
    similarity = round(blended, 3)

    # â”€â”€ Step 3: OpenAI GPT feedback using the research prompt â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    feedback_result = {
        'evaluation':            sim_evaluation,
        'score':                 round(marks_awarded, 2),
        'marks_awarded':         round(marks_awarded, 2),
        'total_marks':           total_marks,
        'similarity':            round(similarity, 3),
        'concepts_identified':   [],
        'missing_concepts':      [],
        'misconceptions':        [],
        'knowledge_gap':         '',
        'feedback':              '',
        'improvement_suggestion': '',
        'improved_answer':       '',
        'model_answer':          expected_answer,
        'ok':                    True,
    }

    try:
        from openai import OpenAI as _OpenAI
        client = _OpenAI(api_key=OPENAI_API_KEY)

        # Auto-generate key concepts from expected answer if not provided
        if not key_concepts:
            key_concepts = ', '.join(
                w for w in expected_answer.replace(',', ' ').replace('.', ' ').split()
                if len(w) > 4
            )[:300]

        feedback_prompt = f"""You are an Adaptive Educational Feedback Generator for programming education.

Your task is to evaluate a student's response to a question and generate personalized feedback.
Evaluation must consider semantic meaning rather than exact keyword matching.

Follow these rules:
1. Compare the student's response with the expected answer and key concepts.
2. Identify correctly understood concepts.
3. Identify missing concepts.
4. Identify misconceptions or technically incorrect statements.
5. Determine the student's level of understanding.
6. Generate feedback that is appropriate for the student's level.
7. First acknowledge what the student understood correctly.
8. Then identify the most important missing or incorrect concept.
9. Give a specific recommendation for improvement.
10. Avoid overwhelming the student with too many concepts.
11. Use simple educational language.
12. Do not penalize valid alternative terminology.
13. Do not provide irrelevant information.
14. Do not reveal hidden reasoning.

INPUT:

Question:
{question}

Expected Answer:
{expected_answer}

Key Concepts:
{key_concepts}

Student Answer:
{student_answer}

Student Level:
{student_level}

Previous Knowledge Gaps:
{prev_gaps}

Previous Performance:
{prev_perf}

Semantic Similarity Score: {round(similarity * 100, 1)}%

OUTPUT:

Return ONLY valid JSON, no markdown, no extra text:
{{
  "evaluation": "Correct | Partially Correct | Incorrect",
  "score": {round(marks_awarded, 2)},
  "concepts_identified": [],
  "missing_concepts": [],
  "misconceptions": [],
  "knowledge_gap": "",
  "feedback": "",
  "improvement_suggestion": "",
  "improved_answer": ""
}}"""

        resp = client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=[{"role": "user", "content": feedback_prompt}],
            temperature=0.3,
            max_tokens=600,
        )
        raw = resp.choices[0].message.content.strip()
        # Strip markdown fences if present
        if '```' in raw:
            raw = raw.split('```')[1]
            if raw.startswith('json'):
                raw = raw[4:]
        s = raw.find('{')
        e = raw.rfind('}') + 1
        if s != -1 and e > 0:
            gpt_data = json.loads(raw[s:e])
            # GPT's evaluation label takes priority â€” if GPT says Correct or
            # Partially Correct, recalculate marks accordingly so a semantically
            # correct answer that scored low on cosine gets the right mark.
            gpt_eval = gpt_data.get('evaluation', sim_evaluation)
            if gpt_eval == 'Correct' and marks_awarded < total_marks:
                marks_awarded = float(total_marks)
            elif gpt_eval == 'Partially Correct' and marks_awarded < round(total_marks * 0.50, 2):
                marks_awarded = round(total_marks * 0.75, 2)
            elif gpt_eval == 'Incorrect':
                marks_awarded = 0.0
            feedback_result['marks_awarded']         = round(marks_awarded, 2)
            feedback_result['score']                 = round(marks_awarded, 2)
            feedback_result['evaluation']            = gpt_eval
            feedback_result['concepts_identified']   = gpt_data.get('concepts_identified', [])
            feedback_result['missing_concepts']      = gpt_data.get('missing_concepts', [])
            feedback_result['misconceptions']        = gpt_data.get('misconceptions', [])
            feedback_result['knowledge_gap']         = gpt_data.get('knowledge_gap', '')
            feedback_result['feedback']              = gpt_data.get('feedback', '')
            feedback_result['improvement_suggestion'] = gpt_data.get('improvement_suggestion', '')
            feedback_result['improved_answer']       = gpt_data.get('improved_answer', '')
    except Exception:
        # GPT unavailable â€” generate basic feedback from similarity score
        pct = round(similarity * 100)
        if similarity >= 0.75:
            feedback_result['feedback'] = f'Great answer! Your response covers {pct}% of the key concepts.'
            feedback_result['improvement_suggestion'] = 'Keep up the good work.'
        elif similarity >= 0.50:
            feedback_result['feedback'] = f'Good attempt. Your answer covers about {pct}% of the expected concepts.'
            feedback_result['improvement_suggestion'] = 'Try to include more specific details in your answer.'
        elif similarity >= 0.30:
            feedback_result['feedback'] = f'Partial answer. About {pct}% of key concepts were addressed.'
            feedback_result['improvement_suggestion'] = 'Review the topic and focus on the core concepts.'
        else:
            feedback_result['feedback'] = 'Your answer needs improvement. Key concepts are missing.'
            feedback_result['improvement_suggestion'] = 'Study the model answer carefully and try again.'
        feedback_result['improved_answer'] = expected_answer

    return JsonResponse(feedback_result)


@csrf_exempt
def test_save_progress(request):
    if request.method != 'POST':
        return JsonResponse({'ok': False})
    try:
        data          = json.loads(request.body)
        subject       = data.get('subject', '').strip()
        q_type        = data.get('q_type', '').strip()
        level         = int(data.get('level', 0))
        score         = float(data.get('score', 0))
        total         = int(data.get('total', 0))
        time_taken    = int(data.get('time_taken', 0))
        module_number = data.get('module_number', '').strip()
        module_name   = data.get('module_name', '').strip()
        unit_name     = data.get('unit_name', '').strip()
    except Exception:
        return JsonResponse({'ok': False})
    if not subject or not q_type or level not in (1, 2, 3):
        return JsonResponse({'ok': False})
    email = request.session.get('email')
    if email:
        try:
            student = register.objects.get(email=email)
            already = StudentPerformance.objects.filter(
                student=student, subject=subject,
                module_number=module_number, unit_name=unit_name,
                question_type=q_type, level=level,
            ).exists()
            if not already:
                StudentPerformance.objects.create(
                    student=student, subject=subject,
                    module_number=module_number, module_name=module_name,
                    unit_name=unit_name, question_type=q_type,
                    level=level, score=score, total=total, time_taken=time_taken,
                )
            QuizPauseState.objects.filter(
                student=student, subject=subject,
                module_number=module_number, unit_name=unit_name,
                question_type=q_type, level=level,
            ).delete()
        except register.DoesNotExist:
            pass
    progress_key = f'quiz_done_{subject}_{module_number}_{unit_name}_{q_type}'
    done_levels  = request.session.get(progress_key, [])
    if level not in done_levels:
        done_levels.append(level)
    request.session[progress_key] = done_levels
    request.session.modified = True
    all_complete = all(lvl in done_levels for lvl in [1, 2, 3])
    total_score, total_possible, total_time = 0, 0, 0
    if all_complete and email:
        try:
            student = register.objects.get(email=email)
            perfs = StudentPerformance.objects.filter(
                student=student, subject=subject,
                module_number=module_number, unit_name=unit_name,
                question_type=q_type, level__in=[1, 2, 3],
            ).order_by('level', 'attempted_at')
            seen_lvls = set()
            for p in perfs:
                if p.level not in seen_lvls:
                    seen_lvls.add(p.level)
                    total_score    += p.score
                    total_possible += p.total
                    total_time     += p.time_taken

            # -- Update ConsolidatedScore for this unit --------------------------
            # Score = sum of student's earned marks across all types x levels.
            # Possible = marks from latest teacher upload for this unit x 3 levels.
            ALL_TYPES = [code for code, _ in GeneratedQuestion.QUESTION_TYPES]
            all_type_perfs = StudentPerformance.objects.filter(
                student=student, subject=subject,
                module_number=module_number, unit_name=unit_name,
            ).order_by('question_type', 'level', 'attempted_at')

            # Deduplicate: first attempt per (type, level) for score only
            type_level_seen = set()
            consolidated_score  = 0.0
            types_completed_set = set()

            for p in all_type_perfs:
                key = (p.question_type, p.level)
                if key not in type_level_seen:
                    type_level_seen.add(key)
                    consolidated_score += p.score

            # Mark a type as completed if all 3 levels are recorded
            for qt in ALL_TYPES:
                if all((qt, lvl) in type_level_seen for lvl in [1, 2, 3]):
                    types_completed_set.add(qt)

            # Compute total_possible from latest upload for this unit x 3 levels
            import json as _json_sp

            def _tmarks_sp(q):
                if q.question_type == 'short':
                    return {'beginner': 2, 'intermediate': 3, 'advanced': 5}.get(q.difficulty, 3)
                if q.question_type == 'rearrange':
                    try:
                        n = len(_json_sp.loads(q.rearrange_items or '[]'))
                        return max(3, min(5, n))
                    except Exception:
                        return 4
                return 1  # mcq, debug

            upload_for_module = _get_upload_for_module(student, subject, module_number)
            if upload_for_module:
                from collections import defaultdict as _dd_sp
                type_marks_sp = _dd_sp(float)
                unit_qs = GeneratedQuestion.objects.filter(
                    upload=upload_for_module,
                    module_number=module_number,
                    unit_name=unit_name,
                ).only('question_type', 'difficulty', 'rearrange_items')
                for q in unit_qs:
                    type_marks_sp[q.question_type] += _tmarks_sp(q)
                # Each type is played across 3 levels
                consolidated_possible = sum(v * 3 for v in type_marks_sp.values())
            else:
                # Fallback: sum of attempt totals
                consolidated_possible = 0.0
                seen_fb = set()
                for p in all_type_perfs:
                    k = (p.question_type, p.level)
                    if k not in seen_fb:
                        seen_fb.add(k)
                        consolidated_possible += p.total

            # Get module_name from DB if not passed
            stored_module_name = module_name
            if not stored_module_name:
                stored_module_name = StudentPerformance.objects.filter(
                    student=student, subject=subject, module_number=module_number,
                ).values_list('module_name', flat=True).first() or ''

            ConsolidatedScore.objects.update_or_create(
                student=student, subject=subject,
                module_number=module_number, unit_name=unit_name,
                defaults={
                    'module_name':      stored_module_name,
                    'total_score':      round(consolidated_score, 2),
                    'total_possible':   round(consolidated_possible, 2),
                    'types_completed':  ','.join(sorted(types_completed_set)),
                }
            )
        except register.DoesNotExist:
            pass
    return JsonResponse({'ok': True, 'done_levels': done_levels,
                         'all_complete': all_complete, 'total_score': total_score,
                         'total_possible': total_possible, 'total_time': total_time})


@csrf_exempt
def test_download_report(request):
    if request.method != 'POST':
        return JsonResponse({'ok': False})
    try:
        data           = json.loads(request.body)
        subject        = data.get('subject', '').strip()
        q_type         = data.get('q_type', '').strip()
        levels_data    = data.get('levels_data', [])
        total_score    = int(data.get('total_score', 0))
        total_possible = int(data.get('total_possible', 0))
        total_time     = int(data.get('total_time', 0))
    except Exception:
        return JsonResponse({'ok': False})
    hrs  = total_time // 3600
    mins = (total_time % 3600) // 60
    secs = total_time % 60
    time_str = (f"{hrs}h {mins}m {secs}s" if hrs else
                f"{mins}m {secs}s" if mins else f"{secs}s")
    type_label = dict(GeneratedQuestion.QUESTION_TYPES).get(q_type, q_type)
    rows_html, q_num = '', 0
    for lobj in levels_data:
        lvl = lobj.get('level', '')
        rows_html += f'<tr class="level-header"><td colspan="4">Level {lvl}</td></tr>'
        for q in lobj.get('questions', []):
            q_num += 1
            cls  = 'correct' if q.get('is_correct') else 'wrong'
            icon = '&#10004;' if q.get('is_correct') else '&#10008;'
            rows_html += (f'<tr class="{cls}-row"><td class="q-num">{q_num}</td>'
                f'<td class="q-text">{q.get("question","")}</td>'
                f'<td class="ans-cell">{q.get("user_answer","") or "â€”"}</td>'
                f'<td class="ans-cell correct-ans">{q.get("correct_answer","") or "â€”"}'
                f' <span class="icon">{icon}</span></td></tr>')
    import datetime
    html = (f'<!DOCTYPE html><html><head><meta charset="UTF-8"/><title>Quiz Report</title>'
        f'<style>body{{font-family:Arial;background:#0d1117;color:#e6edf3;padding:30px;}}'
        f'h1{{font-size:22px;}} .subtitle{{color:#8b949e;font-size:13px;margin-bottom:20px;}}'
        f'.summary{{display:flex;gap:20px;flex-wrap:wrap;margin-bottom:24px;}}'
        f'.stat-box{{background:#161b22;border:1px solid #30363d;border-radius:8px;padding:14px 20px;text-align:center;}}'
        f'.stat-box .val{{font-size:26px;font-weight:700;color:#58a6ff;}}'
        f'.stat-box .lbl{{font-size:11px;color:#8b949e;margin-top:3px;}}'
        f'table{{width:100%;border-collapse:collapse;font-size:13px;}}'
        f'th{{background:#161b22;color:#8b949e;text-align:left;padding:9px 12px;border-bottom:1px solid #30363d;}}'
        f'td{{padding:9px 12px;border-bottom:1px solid #21262d;vertical-align:top;}}'
        f'.level-header td{{background:#1f2937;color:#60a5fa;font-weight:700;text-transform:uppercase;}}'
        f'.correct-row{{background:rgba(34,197,94,.06);}} .wrong-row{{background:rgba(239,68,68,.06);}}'
        f'.q-num{{color:#8b949e;width:36px;text-align:center;}} .correct-ans{{color:#4ade80;}}'
        f'.icon{{font-weight:bold;margin-left:4px;}}'
        f'.correct-row .icon{{color:#4ade80;}} .wrong-row .icon{{color:#f87171;}}'
        f'.footer{{margin-top:20px;color:#8b949e;font-size:11px;text-align:center;}}'
        f'</style></head><body>'
        f'<h1>Quiz Report â€” {subject}</h1>'
        f'<p class="subtitle">Type: {type_label} | {datetime.datetime.now().strftime("%d %b %Y, %I:%M %p")}</p>'
        f'<div class="summary">'
        f'<div class="stat-box"><div class="val">{total_score}/{total_possible}</div><div class="lbl">Score</div></div>'
        f'<div class="stat-box"><div class="val">{time_str}</div><div class="lbl">Time</div></div>'
        f'<div class="stat-box"><div class="val">{round(total_score/total_possible*100) if total_possible else 0}%</div><div class="lbl">Accuracy</div></div>'
        f'</div>'
        f'<table><thead><tr><th>#</th><th>Question</th><th>Your Answer</th><th>Correct Answer</th></tr></thead>'
        f'<tbody>{rows_html}</tbody></table>'
        f'<div class="footer">AI Twin â€“ Quiz Report</div></body></html>')
    response = HttpResponse(html, content_type='text/html')
    response['Content-Disposition'] = (
        f'attachment; filename="quiz_report_{subject.replace(" ","_")}_{q_type}.html"')
    return response



# from concurrent.futures import ThreadPoolExecutor, as_completed

# def _generate_questions(pdf_text: str, subject: str) -> list:
#     """
#     Step 1: Extract module/unit structure from the PDF text.
#     Step 2: For each unit, generate MCQ, short, debug, fill, rearrange questions
#             in parallel, with Bloom's taxonomy levels and difficulty spread.
#     Returns a flat list of question dicts, each carrying module_number, module_name, unit_name.
#     """
#     client  = OpenAI(api_key=OPENAI_API_KEY)
#     content = pdf_text[:3000]

#     VALID_BLOOMS = {'remember', 'understand', 'apply', 'analyze', 'evaluate', 'create'}
#     VALID_DIFF   = {'beginner', 'intermediate', 'advanced'}

#     BLOOMS_HINT = (
#         '"blooms_level": one of remember|understand|apply|analyze|evaluate|create. '
#         '"difficulty": one of beginner|intermediate|advanced. '
#         'Spread questions across all Bloom\'s levels and all difficulty levels.'
#     )

#     # â”€â”€ Step 1: Extract module â†’ unit structure â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
#     struct_prompt = f"""You are analyzing a study material PDF for the subject "{subject}".
# Extract the complete module and unit structure from the text below.

# Return ONLY a valid JSON array, no extra text:
# [
#   {{
#     "module_number": "1",
#     "module_name": "Module Name",
#     "units": [
#       {{"unit_name": "Unit 1: Topic Name"}},
#       {{"unit_name": "Unit 2: Another Topic"}}
#     ]
#   }}
# ]

# If the text has no explicit module/unit headings, infer logical groupings.
# Return at least 1 module with at least 1 unit.

# PDF TEXT:
# {content}"""

#     modules = []
#     try:
#         resp = client.chat.completions.create(
#             model=OPENAI_MODEL,
#             messages=[{"role": "user", "content": struct_prompt}],
#             temperature=0.3,
#             max_tokens=600,
#         )
#         raw = resp.choices[0].message.content.strip()
#         if raw.startswith('```'):
#             raw = raw.split('```')[1]
#             if raw.startswith('json'):
#                 raw = raw[4:]
#             raw = raw.strip()
#         s = raw.find('[')
#         e = raw.rfind(']') + 1
#         if s != -1 and e > 0:
#             modules = json.loads(raw[s:e])
#     except Exception:
#         pass

#     if not modules:
#         modules = [{
#             "module_number": "1",
#             "module_name": subject,
#             "units": [{"unit_name": "Unit 1: Core Concepts"}]
#         }]

#     # â”€â”€ Step 2: Build task list (module Ã— unit Ã— question type) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
#     TARGET = 10  # 10 unique questions per type per unit
#     tasks  = []  # each entry: kwargs dict for _collect_questions

#     for mod in modules:
#         mod_num  = str(mod.get('module_number', '1'))
#         mod_name = mod.get('module_name', 'Module')
#         units    = mod.get('units', []) or [{"unit_name": "Unit 1"}]

#         for unit in units:
#             unit_name = unit.get('unit_name', 'Unit')

#             context_hint = (
#                 f'Subject: "{subject}"'
#                 f'Module {mod_num}: {mod_name}'
#                 f'Unit: {unit_name}'
#                 f'PDF excerpt:{content[:1500]}'
#             )

#             # Each unit gets its own dedup set so questions don't bleed across types
#             seen_questions = set()

#             for q_type in ('mcq', 'short', 'debug', 'fill', 'rearrange'):
#                 tasks.append(dict(
#                     client=client,
#                     q_type=q_type,
#                     target=TARGET,
#                     context_hint=context_hint,
#                     subject=subject,
#                     blooms_hint=BLOOMS_HINT,
#                     mod_num=mod_num,
#                     mod_name=mod_name,
#                     unit_name=unit_name,
#                     valid_blooms=VALID_BLOOMS,
#                     valid_diff=VALID_DIFF,
#                     seen_questions=seen_questions,
#                 ))

#     # â”€â”€ Step 3: Run all tasks in parallel â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
#     all_questions = []
#     with ThreadPoolExecutor(max_workers=8) as executor:
#         futures = {executor.submit(_collect_questions, **kw): kw for kw in tasks}
#         for future in as_completed(futures):
#             kw = futures[future]
#             try:
#                 all_questions.extend(future.result())
#             except Exception as e:
#                 print(f"Question generation failed for "
#                       f"module {kw['mod_num']} / unit {kw['unit_name']} / type {kw['q_type']}: {e}")

#     return all_questions


def teacher_upload(request):
    teacher_email = request.session.get('teacher_email')
    if not teacher_email:
        return redirect('teacherlogin')

    teacher = get_object_or_404(Teacher, email=teacher_email, is_approved=True)

    if request.method == 'POST':
        semester = request.POST.get('semester', '').strip()
        subject  = request.POST.get('subject', '').strip()
        pdf_file = request.FILES.get('pdf_file')

        if not semester or not subject or not pdf_file:
            messages.error(request, 'Please fill all fields and upload a PDF.')
            return render(request, 'teacher_upload.html', {'teacher': teacher})

        upload = TeacherUpload.objects.create(
            teacher=teacher,
            semester=semester,
            subject=subject,
            pdf_file=pdf_file,
        )

        try:
            pdf_text = _read_pdf(upload.pdf_file)
        except Exception as e:
            messages.error(request, f'Could not read PDF: {e}')
            return redirect('teacher_upload')

        if not pdf_text:
            messages.error(request, 'PDF appears to be empty or unreadable.')
            return redirect('teacher_upload')

        try:
            all_questions = _generate_questions(pdf_text, subject)
        except Exception as e:
            messages.error(request, f'AI generation failed: {e}')
            return redirect('teacher_upload')

        if not all_questions:
            messages.error(request, 'No questions could be generated from this PDF.')
            return redirect('teacher_upload')

        # â”€â”€ Deduplicate cross-type repeats â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
        # The AI sometimes generates the same question text for multiple types
        # (e.g. "What is the output?" appears as both MCQ and Short Answer).
        # We keep the first occurrence of each question text per unit; any later
        # question that shares the same normalised text (regardless of type) is
        # dropped so no question ever repeats across the five type sections.
        seen_global: set = set()
        deduped_questions = []
        for q in all_questions:
            # Normalise: lowercase + collapse whitespace
            norm_key = ' '.join(q['question'].strip().lower().split())
            # For debug questions also key on the buggy code so two debug Qs
            # with identical question stems but different buggy_code are kept.
            if q['q_type'] == 'debug' and q.get('buggy_code'):
                norm_key = norm_key + '||' + ' '.join(q['buggy_code'].strip().lower().split())
            # For rearrange, ALL questions share the same stem ("Arrange these lines...").
            # Key on the actual shuffled items instead, so every scenario is unique.
            if q['q_type'] == 'rearrange':
                try:
                    import json as _json
                    items_list = _json.loads(q.get('rearrange_items', '[]'))
                    norm_key = '||'.join(str(x).strip().lower() for x in items_list) or norm_key
                except Exception:
                    pass
            if norm_key and norm_key not in seen_global:
                seen_global.add(norm_key)
                deduped_questions.append(q)
        all_questions = deduped_questions
        # â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

        # Bulk insert instead of one .create() per question
        questions_to_create = [
            GeneratedQuestion(
                upload           = upload,
                question_type    = q['q_type'],
                blooms_level     = q['blooms_level'],
                difficulty       = q['difficulty'],
                module_number    = q['module_number'],
                module_name      = q['module_name'],
                unit_name        = q['unit_name'],
                question         = q['question'],
                option_a         = q['option_a'],
                option_b         = q['option_b'],
                option_c         = q['option_c'],
                option_d         = q['option_d'],
                correct_answer   = q['correct_answer'],
                answer_text      = q['answer_text'],
                buggy_code       = q['buggy_code'],
                rearrange_items  = q['rearrange_items'],
                explanation      = q['explanation'],
            )
            for q in all_questions
        ]
        GeneratedQuestion.objects.bulk_create(questions_to_create)

        return redirect('teacher_upload_result', upload_id=upload.id)

    return render(request, 'teacher_upload.html', {'teacher': teacher})


def teacher_upload_result(request, upload_id):
    teacher_email = request.session.get('teacher_email')
    if not teacher_email:
        return redirect('teacherlogin')

    upload = get_object_or_404(TeacherUpload, id=upload_id)
    qs     = upload.questions.all()

    # Build nested structure: module_number â†’ module_name â†’ unit_name â†’ {q_type: [qs]}
    from collections import OrderedDict
    modules_map = OrderedDict()   # key: (module_number, module_name)

    for q in qs.order_by('module_number', 'id', 'question_type'):
        mod_key  = (q.module_number, q.module_name)
        unit_key = q.unit_name

        if mod_key not in modules_map:
            modules_map[mod_key] = OrderedDict()

        if unit_key not in modules_map[mod_key]:
            modules_map[mod_key][unit_key] = {
                'mcq': [], 'short': [], 'debug': [], 'rearrange': []
            }

        qt = q.question_type
        if qt in modules_map[mod_key][unit_key]:
            modules_map[mod_key][unit_key][qt].append(q)

    # Convert to list for template â€” assign a globally unique unit_id
    modules_list = []
    uid_counter  = 1
    for (mod_num, mod_name), units_dict in modules_map.items():
        units_list = []
        for unit_name, types_dict in units_dict.items():
            total_qs = sum(len(v) for v in types_dict.values())
            units_list.append({
                'unit_id':   uid_counter,          # stable unique integer ID
                'unit_name': unit_name,
                'types':     types_dict,
                'total':     total_qs,
            })
            uid_counter += 1
        modules_list.append({
            'module_number': mod_num,
            'module_name':   mod_name,
            'units':         units_list,
            'total':         sum(u['total'] for u in units_list),
        })

    return render(request, 'teacher_upload_result.html', {
        'upload':       upload,
        'modules_list': modules_list,
        'total_qs':     qs.count(),
    })





from collections import defaultdict
from django.shortcuts import render, redirect
from .models import StudentPerformance, register


def student_performance(request):
    if "email" not in request.session:
        return redirect("login")

    student = register.objects.get(email=request.session["email"])

    performances = StudentPerformance.objects.filter(
        student=student
    ).order_by("subject", "question_type", "level")

    subjects = defaultdict(lambda: defaultdict(list))

    total_score = 0
    total_time  = 0

    for p in performances:
        subjects[p.subject][p.get_question_type_display()].append(p)
        total_score += p.score
        total_time  += p.time_taken

    # Convert nested defaultdicts to plain dicts so Django template can iterate them
    subjects_plain = {subj: dict(type_map) for subj, type_map in subjects.items()}

    # Consolidated scores per unit (across all question types x all levels)
    consolidated = ConsolidatedScore.objects.filter(
        student=student
    ).order_by('subject', 'module_number', 'unit_name')

    # -- Compute grand_possible from the latest teacher-uploaded questions -----
    # Batch: 1 query for all enrollments, 1 for all uploads, 1 for all questions.
    import json as _json

    def _tmarks(q):
        if q.question_type == 'short':
            return {'beginner': 2, 'intermediate': 3, 'advanced': 5}.get(q.difficulty, 3)
        if q.question_type == 'rearrange':
            try:
                n = len(_json.loads(q.rearrange_items or '[]'))
                return max(3, min(5, n))
            except Exception:
                return 4
        return 1  # mcq, debug

    enrollments = StudentEnrollment.objects.filter(
        student=student, status='APPROVE'
    ).select_related('teacher')

    # For each (teacher, subject) pair find the latest upload id in one shot
    teacher_subject_pairs = [(enr.teacher_id, enr.subject) for enr in enrollments]

    # Batch-fetch latest upload per (teacher, subject) using a single query
    # then pick the newest per pair in Python
    if teacher_subject_pairs:
        teacher_ids = list({tid for tid, _ in teacher_subject_pairs})
        all_uploads = (
            TeacherUpload.objects
            .filter(teacher_id__in=teacher_ids)
            .order_by('teacher_id', 'subject', '-uploaded_at')
            .only('id', 'teacher_id', 'subject', 'uploaded_at')
        )
        # Pick latest per (teacher_id, subject)
        latest_upload_map = {}   # (teacher_id, subject) -> upload_id
        for u in all_uploads:
            key = (u.teacher_id, u.subject)
            if key not in latest_upload_map:   # already sorted newest-first
                latest_upload_map[key] = u.id

        wanted_upload_ids = [
            latest_upload_map[(tid, subj)]
            for tid, subj in teacher_subject_pairs
            if (tid, subj) in latest_upload_map
        ]
        # Batch-fetch all questions for those uploads at once
        all_questions = GeneratedQuestion.objects.filter(
            upload_id__in=wanted_upload_ids
        ).only('upload_id', 'question_type', 'difficulty', 'rearrange_items')

        # Group by upload_id in Python
        from collections import defaultdict as _dd_q
        qs_by_upload = _dd_q(list)
        for q in all_questions:
            qs_by_upload[q.upload_id].append(q)

        grand_possible = 0.0
        for tid, subj in teacher_subject_pairs:
            uid = latest_upload_map.get((tid, subj))
            if uid is None:
                continue
            grand_possible += sum(_tmarks(q) for q in qs_by_upload[uid]) * 3
        grand_possible = round(grand_possible, 2)
    else:
        grand_possible = 0.0
    total_possible = grand_possible   # for the "Quiz Score" card denominator

    # Student's actual earned score = sum of all StudentPerformance scores
    grand_score = round(total_score, 2)

    # -- Weekly performance breakdown (reuse already-fetched performances) ----
    from datetime import date, timedelta
    from collections import OrderedDict as _OD
    LEVEL_MULT = {1: 1.0, 2: 1.5, 3: 2.0}
    TYPE_DISPLAY = dict(GeneratedQuestion.QUESTION_TYPES)

    # Sort the already-fetched queryset by attempted_at in Python (no extra DB hit)
    sorted_perfs = sorted(performances, key=lambda p: p.attempted_at)

    if sorted_perfs:
        first_date  = sorted_perfs[0].attempted_at.date()
        today       = date.today()
        first_monday = first_date - timedelta(days=first_date.weekday())
        week_data   = _OD()
        week_start  = first_monday
        week_num    = 1
        while week_start <= today:
            week_end = week_start + timedelta(days=6)
            week_data[week_num] = {
                'label':     f"Week {week_num}",
                'date_range': f"{week_start.strftime('%d %b')} - {week_end.strftime('%d %b %Y')}",
                'score':     0.0, 'time': 0, 'attempts': 0,
                'xp':        0,   'subjects': set(), 'types': set(),
            }
            week_start += timedelta(days=7)
            week_num   += 1

        for p in sorted_perfs:
            wn = (p.attempted_at.date() - first_monday).days // 7 + 1
            if wn in week_data:
                b = week_data[wn]
                b['score']    += p.score
                b['time']     += p.time_taken
                b['attempts'] += 1
                b['xp']       += int(p.score * 10 * LEVEL_MULT.get(p.level, 1.0))
                b['subjects'].add(p.subject)
                b['types'].add(TYPE_DISPLAY.get(p.question_type, p.question_type))

        weekly_list = []
        for wn, wd in week_data.items():
            if wd['attempts'] == 0:
                continue
            # Percentage = earned this week vs grand total possible
            pct = round(wd['score'] / grand_possible * 100) if grand_possible > 0 else 0
            weekly_list.append({
                'week_num':   wn,
                'label':      wd['label'],
                'date_range': wd['date_range'],
                'score':      round(wd['score'], 1),
                'possible':   round(grand_possible, 1),
                'pct':        pct,
                'time':       wd['time'],
                'attempts':   wd['attempts'],
                'xp':         wd['xp'],
                'subjects':   len(wd['subjects']),
                'types':      len(wd['types']),
                'levels':     wd['attempts'],
            })
    else:
        weekly_list = []

    # -- Quiz XP ---------------------------------------------------------------
    SHORT_TYPES = {'short'}
    quiz_xp = 0
    for p in performances:
        if p.score > 0:
            xp_rate = 5 if p.question_type in SHORT_TYPES else 2
            quiz_xp += xp_rate

    context = {
        "student":             student,
        "subjects":            subjects_plain,
        "total_score":         round(total_score, 2),
        "total_possible":      total_possible,
        "total_time":          total_time,
        "grand_score":         grand_score,
        "grand_possible":      grand_possible,
        "total_xp":            quiz_xp,
        "quiz_xp":             quiz_xp,
        "consolidated_scores": consolidated,
        "types_list":          list(GeneratedQuestion.QUESTION_TYPES),
        "weekly_list":         weekly_list,
    }

    return render(request, "student_performance.html", context)
def learning_status(request):
    if "email" not in request.session:
        return redirect("login")

    student = register.objects.get(email=request.session["email"])

    # â”€â”€ Compute XP for the logged-in student â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    # XP formula:
    # Achievement quiz: 2 XP per correct answer (MCQ/Debug/Rearrange), 5 XP per correct (Short)
    SHORT_TYPES_LS = {'short'}

    def compute_xp(perfs):
        xp = 0
        for p in perfs:
            if p.score > 0:
                xp += 5 if p.question_type in SHORT_TYPES_LS else 2
        return xp

    my_perfs = StudentPerformance.objects.filter(student=student)
    my_xp    = compute_xp(my_perfs)

    # â”€â”€ XP level tiers â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    XP_TIERS = [
        (0,    'Novice',    'N', '#94a3b8'),
        (100,  'Learner',   'L', '#60a5fa'),
        (300,  'Explorer',  'E', '#34d399'),
        (600,  'Achiever',  'A', '#facc15'),
        (1000, 'Scholar',   'S', '#f97316'),
        (1500, 'Master',    'M', '#a78bfa'),
        (2500, 'Champion',  'C', '#f472b6'),
        (4000, 'Legend',    'L', '#fbbf24'),
    ]

    current_tier = XP_TIERS[0]
    next_tier    = XP_TIERS[1] if len(XP_TIERS) > 1 else None
    for i, tier in enumerate(XP_TIERS):
        if my_xp >= tier[0]:
            current_tier = tier
            next_tier    = XP_TIERS[i + 1] if i + 1 < len(XP_TIERS) else None

    xp_to_next   = (next_tier[0] - my_xp) if next_tier else 0
    xp_progress  = 0
    if next_tier:
        span = next_tier[0] - current_tier[0]
        done = my_xp - current_tier[0]
        xp_progress = int(done / span * 100) if span > 0 else 100
    else:
        xp_progress = 100   # max tier

    # â”€â”€ Badges earned â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    # Derive badges from what the student has done
    badges = []

    completed_subjects = set(my_perfs.values_list('subject', flat=True).distinct())
    completed_qtypes   = set(my_perfs.values_list('question_type', flat=True).distinct())

    # Subject badges
    for subj in completed_subjects:
        badges.append({'icon': 'book', 'name': subj, 'desc': 'Subject completed', 'color': '#6366f1'})

    # Type badges
    type_icons = {'mcq': 'check-circle', 'short': 'pen', 'debug': 'bug', 'rearrange': 'shuffle'}
    type_names = {'mcq': 'MCQ Master', 'short': 'Short Answer Pro',
                  'debug': 'Bug Hunter', 'rearrange': 'Rearrange Wizard'}
    for qt in completed_qtypes:
        badges.append({
            'icon':  type_icons.get(qt, 'star'),
            'name':  type_names.get(qt, qt),
            'desc':  'Question type mastered',
            'color': '#0ea5e9',
        })

    # Level badges
    max_level = 0
    if my_perfs.filter(level=1).exists(): max_level = 1
    if my_perfs.filter(level=2).exists(): max_level = 2
    if my_perfs.filter(level=3).exists(): max_level = 3

    if max_level >= 1: badges.append({'icon': 'star',       'name': 'Beginner',     'desc': 'Completed Level 1', 'color': '#34d399'})
    if max_level >= 2: badges.append({'icon': 'star-half',  'name': 'Intermediate', 'desc': 'Completed Level 2', 'color': '#facc15'})
    if max_level >= 3: badges.append({'icon': 'trophy',     'name': 'Advanced',     'desc': 'Completed Level 3', 'color': '#f97316'})

    # XP milestone badges
    if my_xp >= 100:  badges.append({'icon': 'fire',   'name': '100 XP Club',   'desc': 'Earned 100+ XP',  'color': '#f97316'})
    if my_xp >= 500:  badges.append({'icon': 'gem',    'name': '500 XP Elite',  'desc': 'Earned 500+ XP',  'color': '#a78bfa'})
    if my_xp >= 1000: badges.append({'icon': 'crown',  'name': 'XP Legend',     'desc': 'Earned 1000+ XP', 'color': '#fbbf24'})

    # Dedicated learner badge
    if my_perfs.count() >= 5:
        badges.append({'icon': 'calendar-check', 'name': 'Dedicated Learner', 'desc': '5+ quiz attempts', 'color': '#06b6d4'})

    # Perfect score badge
    perfect = any(p.score == p.total and p.total > 0 for p in my_perfs)
    if perfect:
        badges.append({'icon': 'circle-check', 'name': 'Perfect Score', 'desc': 'Got full marks', 'color': '#22c55e'})

    # -- Batched grand_possible helper (single set of queries for ALL students) -
    import json as _json_ls

    def _tmarks_ls(q):
        if q.question_type == 'short':
            return {'beginner': 2, 'intermediate': 3, 'advanced': 5}.get(q.difficulty, 3)
        if q.question_type == 'rearrange':
            try:
                n = len(_json_ls.loads(q.rearrange_items or '[]'))
                return max(3, min(5, n))
            except Exception:
                return 4
        return 1  # mcq, debug

    # 1. Fetch all APPROVE enrollments for every leaderboard student at once
    all_students = list(register.objects.filter(performances__isnull=False).distinct())
    all_student_ids = [s.id for s in all_students] + [student.id]

    all_enrollments = (
        StudentEnrollment.objects
        .filter(student_id__in=all_student_ids, status='APPROVE')
        .select_related('teacher')
        .only('student_id', 'teacher_id', 'subject', 'teacher__id')
    )

    # Map student_id -> list of (teacher_id, subject)
    from collections import defaultdict as _dd_ls
    enr_map = _dd_ls(list)
    for enr in all_enrollments:
        enr_map[enr.student_id].append((enr.teacher_id, enr.subject))

    # 2. Collect all (teacher_id, subject) pairs and batch-fetch latest uploads
    all_pairs = set()
    for pairs in enr_map.values():
        all_pairs.update(pairs)

    teacher_ids_ls = list({tid for tid, _ in all_pairs})
    all_uploads_ls = (
        TeacherUpload.objects
        .filter(teacher_id__in=teacher_ids_ls)
        .order_by('teacher_id', 'subject', '-uploaded_at')
        .only('id', 'teacher_id', 'subject')
    )
    latest_upload_map_ls = {}   # (teacher_id, subject) -> upload_id
    for u in all_uploads_ls:
        key = (u.teacher_id, u.subject)
        if key not in latest_upload_map_ls:
            latest_upload_map_ls[key] = u.id

    # 3. Batch-fetch all questions for those uploads
    wanted_ids_ls = list(latest_upload_map_ls.values())
    all_qs_ls = GeneratedQuestion.objects.filter(
        upload_id__in=wanted_ids_ls
    ).only('upload_id', 'question_type', 'difficulty', 'rearrange_items')

    qs_by_upload_ls = _dd_ls(list)
    for q in all_qs_ls:
        qs_by_upload_ls[q.upload_id].append(q)

    # 4. Pre-compute grand_possible per student
    def _grand_possible_for_id(sid):
        total = 0.0
        for tid, subj in enr_map.get(sid, []):
            uid = latest_upload_map_ls.get((tid, subj))
            if uid:
                total += sum(_tmarks_ls(q) for q in qs_by_upload_ls[uid]) * 3
        return round(total, 2)

    grand_possible = _grand_possible_for_id(student.id)

    # -- Global leaderboard (batched: 1 query for all perfs) ------------------
    all_perfs_ls = StudentPerformance.objects.filter(
        student_id__in=[s.id for s in all_students]
    ).only('student_id', 'score', 'total', 'question_type')

    # Aggregate per student
    perf_agg = _dd_ls(lambda: {'score': 0.0, 'total': 0.0, 'perfs': []})
    for p in all_perfs_ls:
        perf_agg[p.student_id]['score'] += p.score
        perf_agg[p.student_id]['perfs'].append(p)

    board_raw = []
    for s in all_students:
        agg   = perf_agg[s.id]
        s_xp  = compute_xp(agg['perfs'])
        board_raw.append({
            'student': s,
            'xp':      s_xp,
            'score':   round(agg['score'], 2),
            'total':   _grand_possible_for_id(s.id),
        })

    board_raw.sort(key=lambda x: x['xp'], reverse=True)

    leaderboard = []
    my_rank = None
    for idx, entry in enumerate(board_raw, start=1):
        entry['rank'] = idx
        if entry['student'].id == student.id:
            my_rank = idx
        leaderboard.append(entry)

    # Stats summary (use already-fetched perfs, no extra queries)
    my_perf_list    = perf_agg[student.id]['perfs']
    total_attempts  = len(my_perf_list)
    total_score_sum = round(sum(p.score for p in my_perf_list), 2)
    total_poss_sum  = grand_possible
    accuracy        = round(total_score_sum / total_poss_sum * 100, 1) if total_poss_sum else 0

    # -- Subject skill mastery ------------------------------------------------
    subj_data = {}
    for p in my_perf_list:
        if p.subject not in subj_data:
            subj_data[p.subject] = {'score': 0, 'total': 0}
        subj_data[p.subject]['score'] += p.score
        subj_data[p.subject]['total'] += p.total

    subject_mastery = []
    for subj, vals in sorted(subj_data.items()):
        pct = round(vals['score'] / vals['total'] * 100) if vals['total'] else 0
        subject_mastery.append({'subject': subj, 'pct': pct})

    return render(request, 'learning_status.html', {
        'student':         student,
        'my_xp':           my_xp,
        'current_tier':    current_tier,
        'next_tier':       next_tier,
        'xp_to_next':      xp_to_next,
        'xp_progress':     xp_progress,
        'badges':          badges,
        'leaderboard':     leaderboard[:20],
        'my_rank':         my_rank,
        'total_attempts':  total_attempts,
        'accuracy':        accuracy,
        'total_score_sum': total_score_sum,
        'total_poss_sum':  total_poss_sum,
        'subject_mastery': subject_mastery,
    })



# --- Teacher Leaderboard -------------------------------------------------------

def teacher_leaderboard(request):
    """XP leaderboard for all APPROVED students under the logged-in teacher."""
    import json as _jlb
    from collections import defaultdict as _dlb
    from django.shortcuts import get_object_or_404 as _goo
    from .models import (Teacher as _T, StudentEnrollment as _SE,
                         TeacherUpload as _TU, GeneratedQuestion as _GQ,
                         StudentPerformance as _SPLB)

    teacher_email = request.session.get('teacher_email')
    if not teacher_email:
        return redirect('teacherlogin')

    teacher = _goo(_T, email=teacher_email, is_approved=True)

    # 1 query: approved enrollments
    approved_students = list(
        _SE.objects.filter(teacher=teacher, status='APPROVE')
        .select_related('student')
        .order_by('student__name')
        .values_list('student', flat=True)
        .distinct()
    )

    if not approved_students:
        return render(request, 'teacher_leaderboard.html', {
            'teacher': teacher, 'leaderboard': [], 'fixed_total_possible': 0,
        })

    # Re-fetch student objects in one query
    from .models import register as _Reg
    student_objs = {s.id: s for s in _Reg.objects.filter(id__in=approved_students)}
    ordered_students = [student_objs[sid] for sid in approved_students if sid in student_objs]

    # --- marks helper ---------------------------------------------------------
    def _tm(q):
        if q.question_type == 'short':
            return {'beginner': 2, 'intermediate': 3, 'advanced': 5}.get(q.difficulty, 3)
        if q.question_type == 'rearrange':
            try:
                n = len(_jlb.loads(q.rearrange_items or '[]'))
                return max(3, min(5, n))
            except Exception:
                return 4
        return 1

    # 2 queries: latest uploads + questions for fixed_total_possible
    teacher_subjects = [s for s in [teacher.subject1, teacher.subject2,
                                     teacher.subject3, teacher.subject4] if s]
    fixed_total_possible = 0.0
    if teacher_subjects:
        latest_uid = {}
        for u in (_TU.objects.filter(teacher=teacher, subject__in=teacher_subjects)
                  .order_by('subject', '-uploaded_at').only('id', 'subject')):
            latest_uid.setdefault(u.subject, u.id)

        if latest_uid:
            qs_map = _dlb(list)
            for q in (_GQ.objects.filter(upload_id__in=latest_uid.values())
                      .only('upload_id', 'question_type', 'difficulty', 'rearrange_items')):
                qs_map[q.upload_id].append(q)
            for uid in latest_uid.values():
                fixed_total_possible += sum(_tm(q) for q in qs_map[uid]) * 3
    fixed_total_possible = round(fixed_total_possible, 2)

    # 1 query: all performances for all students
    perfs_by_sid = _dlb(list)
    for p in (_SPLB.objects.filter(student_id__in=approved_students)
              .only('student_id', 'score', 'question_type')):
        perfs_by_sid[p.student_id].append(p)

    # Build board
    board = []
    for s in ordered_students:
        sp  = perfs_by_sid[s.id]
        xp  = sum((5 if p.question_type == 'short' else 2) for p in sp if p.score > 0)
        board.append({
            'student': s,
            'xp':      xp,
            'score':   round(sum(p.score for p in sp), 2),
            'total':   fixed_total_possible,
        })

    board.sort(key=lambda x: x['xp'], reverse=True)
    for idx, entry in enumerate(board, start=1):
        entry['rank'] = idx

    return render(request, 'teacher_leaderboard.html', {
        'teacher':              teacher,
        'leaderboard':          board,
        'fixed_total_possible': fixed_total_possible,
    })
