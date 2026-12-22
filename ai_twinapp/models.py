from django.db import models


# Create your models here.
class register(models.Model):
    UNIVERSITY_CHOICES = [
        ('Calicut University', 'Calicut University'),
        ('Kannur University', 'Kannur University'),
        ('MG University', 'MG University'),
        ('Kerala University', 'Kerala University'),
        ('Cochin University (CUSAT)', 'Cochin University (CUSAT)'),
        ('APJ Abdul Kalam Technological University', 'APJ Abdul Kalam Technological University'),
        ('Bharathiar University', 'Bharathiar University'),
        ('Bharathidasan University', 'Bharathidasan University'),
        ('Anna University', 'Anna University'),
        ('Other', 'Other'),
    ]

    COURSE_CHOICES = [
        ('BSc Computer Science', 'BSc Computer Science'),
        ('BSc Information Technology', 'BSc Information Technology'),
        ('BCA', 'BCA'),
        ('BCom', 'BCom'),
        ('BCom Computer Application', 'BCom Computer Application'),
        ('BA', 'BA'),
        ('BSc Mathematics', 'BSc Mathematics'),
        ('BSc Physics', 'BSc Physics'),
        ('BTech', 'BTech'),
        ('Other', 'Other'),
    ]

    name = models.CharField(max_length=255, null=True, blank=True)
    email = models.EmailField(max_length=255, unique=True)
    semester = models.CharField(max_length=15, null=True)
    university = models.CharField(max_length=255, choices=UNIVERSITY_CHOICES, null=True, blank=True)
    course = models.CharField(max_length=255, choices=COURSE_CHOICES, null=True, blank=True)
    subjects = models.CharField(max_length=500, null=True, blank=True)
    password = models.CharField(max_length=255)

    def __str__(self):
        return self.name or self.email


class Teacher(models.Model):
    UNIVERSITY_CHOICES = [
        ('Calicut University', 'Calicut University'),
        ('Kannur University', 'Kannur University'),
        ('MG University', 'MG University'),
        ('Kerala University', 'Kerala University'),
        ('Cochin University (CUSAT)', 'Cochin University (CUSAT)'),
        ('APJ Abdul Kalam Technological University', 'APJ Abdul Kalam Technological University'),
        ('Bharathiar University', 'Bharathiar University'),
        ('Bharathidasan University', 'Bharathidasan University'),
        ('Anna University', 'Anna University'),
        ('Other', 'Other'),
    ]

    COURSE_CHOICES = [
        ('BSc Computer Science', 'BSc Computer Science'),
        ('BSc Information Technology', 'BSc Information Technology'),
        ('BCA', 'BCA'),
        ('BCom', 'BCom'),
        ('BCom Computer Application', 'BCom Computer Application'),
        ('BA', 'BA'),
        ('BSc Mathematics', 'BSc Mathematics'),
        ('BSc Physics', 'BSc Physics'),
        ('BTech', 'BTech'),
        ('Other', 'Other'),
    ]

    STATUS_CHOICES = [
        ('PENDING', 'PENDING'),
        ('APPROVE', 'APPROVE'),
        ('REJECT', 'REJECT'),
    ]

    name = models.CharField(max_length=255, null=True, blank=True)
    email = models.EmailField(max_length=255, unique=True)
    password = models.CharField(max_length=255)
    
    university = models.CharField(max_length=255, choices=UNIVERSITY_CHOICES, null=True, blank=True)
    course = models.CharField(max_length=255, choices=COURSE_CHOICES, null=True, blank=True)
    subject1 = models.CharField(max_length=255, null=True, blank=True)
    subject2 = models.CharField(max_length=255, null=True, blank=True)
    subject3 = models.CharField(max_length=255, null=True, blank=True)
    subject4 = models.CharField(max_length=255, null=True, blank=True)
    status = models.CharField(max_length=50, choices=STATUS_CHOICES, default='pending')
    is_approved = models.BooleanField(default=False)
    is_rejected = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name or self.email


# ─── Student ↔ Teacher Enrollment ─────────────────────────────────────────────

class StudentEnrollment(models.Model):
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('APPROVE', 'Approved'),
        ('REJECT', 'Rejected'),
    ]

    student  = models.ForeignKey(register, on_delete=models.CASCADE, related_name='enrollments')
    teacher  = models.ForeignKey(Teacher,  on_delete=models.CASCADE, related_name='enrollments')
    subject  = models.CharField(max_length=255)
    status   = models.CharField(max_length=10, choices=STATUS_CHOICES, default='PENDING')
    enrolled_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('student', 'teacher')

    def __str__(self):
        return f"{self.student.name} → {self.teacher.name} ({self.subject}) [{self.status}]"



# ─── Upload & Generated Questions ─────────────────────────────────────────────

class TeacherUpload(models.Model):
    teacher = models.ForeignKey(
        Teacher, on_delete=models.CASCADE, related_name='uploads'
    )
    semester = models.CharField(max_length=5)
    subject  = models.CharField(max_length=255)
    pdf_file = models.FileField(upload_to='teacher_uploads/')
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.teacher.name} – Sem {self.semester} – {self.subject}"


class GeneratedQuestion(models.Model):
    QUESTION_TYPES = [
        ('mcq',       'MCQ'),
        ('short',     'Short Answer'),
        ('debug',     'Debugging'),
        ('rearrange', 'Rearranging'),
    ]

    BLOOMS_LEVELS = [
        ('remember',  'Remember'),
        ('understand','Understand'),
        ('apply',     'Apply'),
        ('analyze',   'Analyze'),
        ('evaluate',  'Evaluate'),
        ('create',    'Create'),
    ]

    DIFFICULTY_LEVELS = [
        ('beginner',     'Beginner'),
        ('intermediate', 'Intermediate'),
        ('advanced',     'Advanced'),
    ]

    upload         = models.ForeignKey(TeacherUpload, on_delete=models.CASCADE, related_name='questions')
    question_type  = models.CharField(max_length=10, choices=QUESTION_TYPES)
    blooms_level   = models.CharField(max_length=10, choices=BLOOMS_LEVELS, default='remember')
    difficulty     = models.CharField(max_length=15, choices=DIFFICULTY_LEVELS, default='beginner')
    module_number  = models.CharField(max_length=20, blank=True, default='')
    module_name    = models.CharField(max_length=300, blank=True, default='')
    unit_name      = models.CharField(max_length=300, blank=True, default='')
    question       = models.TextField()
    option_a       = models.CharField(max_length=500, blank=True)
    option_b       = models.CharField(max_length=500, blank=True)
    option_c       = models.CharField(max_length=500, blank=True)
    option_d       = models.CharField(max_length=500, blank=True)
    correct_answer = models.CharField(max_length=10, blank=True)
    answer_text    = models.TextField(blank=True)
    buggy_code     = models.TextField(blank=True)
    rearrange_items = models.TextField(blank=True)
    explanation    = models.TextField(blank=True)

    def __str__(self):
        return f"[{self.question_type}][{self.blooms_level}][{self.difficulty}] {self.question[:60]}"


# ─── Student Performance ───────────────────────────────────────────────────────

# ─── Creativity Test ──────────────────────────────────────────────────────────


class StudentPerformance(models.Model):
    student       = models.ForeignKey(register, on_delete=models.CASCADE, related_name='performances')
    subject       = models.CharField(max_length=255)
    module_number = models.CharField(max_length=20, blank=True, default='')
    module_name   = models.CharField(max_length=300, blank=True, default='')
    unit_name     = models.CharField(max_length=300, blank=True, default='')
    question_type = models.CharField(max_length=10, choices=GeneratedQuestion.QUESTION_TYPES)
    level         = models.PositiveSmallIntegerField()   # 1, 2, or 3
    score         = models.FloatField(default=0.0)
    total         = models.FloatField(default=0.0)
    time_taken    = models.PositiveIntegerField(default=0)
    attempted_at  = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-attempted_at']

    def __str__(self):
        return (
            f"{self.student.name} | {self.subject} | "
            f"{self.question_type} L{self.level} → {self.score}/{self.total}"
        )


class ConsolidatedScore(models.Model):
    student       = models.ForeignKey(register, on_delete=models.CASCADE, related_name='consolidated_scores')
    subject       = models.CharField(max_length=255)
    module_number = models.CharField(max_length=20, blank=True, default='')
    module_name   = models.CharField(max_length=300, blank=True, default='')
    unit_name     = models.CharField(max_length=300, blank=True, default='')
    total_score   = models.FloatField(default=0.0)   # sum of scores across all types × levels
    total_possible= models.FloatField(default=0.0)   # sum of totals across all types × levels
    types_completed = models.CharField(max_length=100, blank=True, default='')  # comma-separated completed types
    updated_at    = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']
        unique_together = ('student', 'subject', 'module_number', 'unit_name')

    def __str__(self):
        return (
            f"{self.student.name} | {self.subject} | "
            f"M{self.module_number} {self.unit_name} → "
            f"{self.total_score}/{self.total_possible}"
        )


class QuizPauseState(models.Model):
    student       = models.ForeignKey(register, on_delete=models.CASCADE, related_name='pause_states')
    subject       = models.CharField(max_length=255)
    module_number = models.CharField(max_length=20, blank=True, default='')
    module_name   = models.CharField(max_length=300, blank=True, default='')
    unit_name     = models.CharField(max_length=300, blank=True, default='')
    question_type = models.CharField(max_length=10)
    level         = models.PositiveSmallIntegerField()
    current_idx   = models.PositiveSmallIntegerField(default=0)  # index of paused question
    score         = models.FloatField(default=0)                 # score so far
    time_elapsed  = models.PositiveIntegerField(default=0)       # total seconds elapsed
    answer_log    = models.TextField(default='[]')               # JSON list of answered Qs
    paused_at     = models.DateTimeField(auto_now=True)

    class Meta:
        # One active pause state per student+subject+module+unit+type+level
        unique_together = ('student', 'subject', 'module_number', 'unit_name', 'question_type', 'level')

    def __str__(self):
        return (f"{self.student.name} | {self.subject} | "
                f"M{self.module_number} {self.unit_name} | "
                f"{self.question_type} L{self.level} @ Q{self.current_idx}")
