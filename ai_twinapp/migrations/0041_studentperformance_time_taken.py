from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('ai_twinapp', '0040_register_course_register_subjects_teacher_course_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='studentperformance',
            name='time_taken',
            field=models.PositiveIntegerField(default=0),
        ),
    ]
