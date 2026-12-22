from django.contrib import admin
from .models import (
    register,
    Teacher,
    StudentEnrollment,
    TeacherUpload,
    GeneratedQuestion,
    StudentPerformance,
    QuizPauseState,
)


# ─────────────────────────────────────────────
# Register
# ─────────────────────────────────────────────

@admin.register(register)
class RegisterAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'name',
        'email',
       
        'semester',
        'university',
        'course',
    )

    search_fields = (
        'name',
        'email',
        'contact',
    )

    list_filter = (
        'semester',
        'university',
        'course',
    )


# ─────────────────────────────────────────────
# Teacher
# ─────────────────────────────────────────────

@admin.register(Teacher)
class TeacherAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'name',
        'email',
        'university',
        'course',
        'status',
        'is_approved',
        'is_rejected',
        'created_at',
    )

    search_fields = (
        'name',
        'email',
        'phone',
    )

    list_filter = (
        'university',
        'course',
        'status',
        'is_approved',
        'is_rejected',
    )


# ─────────────────────────────────────────────
# Student Enrollment
# ─────────────────────────────────────────────

@admin.register(StudentEnrollment)
class StudentEnrollmentAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'student',
        'teacher',
        'subject',
        'status',
        'enrolled_at',
    )

    search_fields = (
        'student__name',
        'student__email',
        'teacher__name',
        'teacher__email',
        'subject',
    )

    list_filter = (
        'status',
        'subject',
        'enrolled_at',
    )


# ─────────────────────────────────────────────
# Teacher Upload
# ─────────────────────────────────────────────

@admin.register(TeacherUpload)
class TeacherUploadAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'teacher',
        'semester',
        'subject',
        'pdf_file',
        'uploaded_at',
    )

    search_fields = (
        'teacher__name',
        'teacher__email',
        'subject',
    )

    list_filter = (
        'semester',
        'subject',
        'uploaded_at',
    )


# ─────────────────────────────────────────────
# Generated Questions
# ─────────────────────────────────────────────

@admin.register(GeneratedQuestion)
class GeneratedQuestionAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'upload',
        'question_type',
        'blooms_level',
        'difficulty',
        'module_number',
        'module_name',
        'unit_name',
        'question_short',
    )

    search_fields = (
        'question',
        'module_name',
        'unit_name',
        'upload__subject',
        'upload__teacher__name',
    )

    list_filter = (
        'question_type',
        'blooms_level',
        'difficulty',
        'module_number',
        'module_name',
        'unit_name',
    )

    def question_short(self, obj):
        return obj.question[:80]

    question_short.short_description = 'Question'



# ─────────────────────────────────────────────
# Student Performance
# ─────────────────────────────────────────────

@admin.register(StudentPerformance)
class StudentPerformanceAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'student',
        'subject',
        'module_number',
        'module_name',
        'unit_name',
        'question_type',
        'level',
        'score',
        'total',
        'time_taken',
        'attempted_at',
    )

    search_fields = (
        'student__name',
        'student__email',
        'subject',
        'module_name',
        'unit_name',
    )

    list_filter = (
        'subject',
        'question_type',
        'level',
        'module_number',
        'attempted_at',
    )


# ─────────────────────────────────────────────
# Quiz Pause State
# ─────────────────────────────────────────────

@admin.register(QuizPauseState)
class QuizPauseStateAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'student',
        'subject',
        'module_number',
        'module_name',
        'unit_name',
        'question_type',
        'level',
        'current_idx',
        'score',
        'time_elapsed',
        'paused_at',
    )

    search_fields = (
        'student__name',
        'student__email',
        'subject',
        'module_name',
        'unit_name',
    )

    list_filter = (
        'subject',
        'question_type',
        'level',
        'module_number',
        'paused_at',
    )