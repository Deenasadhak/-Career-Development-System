from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('CarrierApp', '0011_pushdevice_reminderpreference_reminderdelivery'),
    ]

    operations = [
        migrations.AddField(
            model_name='discussion',
            name='flagged',
            field=models.BooleanField(default=False),
        ),
    ]
