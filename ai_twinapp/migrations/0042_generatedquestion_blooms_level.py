from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('ai_twinapp', '0041_studentperformance_time_taken'),
    ]

    operations = [
        migrations.AddField(
            model_name='generatedquestion',
            name='blooms_level',
            field=models.CharField(
                choices=[
                    ('remember',   'Remember'),
                    ('understand', 'Understand'),
                    ('apply',      'Apply'),
                    ('analyze',    'Analyze'),
                    ('evaluate',   'Evaluate'),
                    ('create',     'Create'),
                ],
                default='remember',
                max_length=10,
            ),
        ),
    ]
