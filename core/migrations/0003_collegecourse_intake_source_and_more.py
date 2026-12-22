from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0002_rename_cutoff_mark_collegecourse_cutoff_general_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='collegecourse',
            name='intake_source',
            field=models.URLField(blank=True),
        ),
        migrations.AddField(
            model_name='collegecourse',
            name='programme_source',
            field=models.URLField(blank=True),
        ),
        migrations.AddField(
            model_name='collegecourse',
            name='reviewed_on',
            field=models.DateField(blank=True, null=True),
        ),
    ]
