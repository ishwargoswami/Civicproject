from django.db import migrations, models


class Migration(migrations.Migration):
    """Forget the reward models but leave their tables and rows alone.

    To delete the old data for good, run ``manage.py drop_retired_tables``.
    """

    dependencies = [('accounts', '0006_update_phone_validator')]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.DeleteModel('UserAchievement'),
                migrations.DeleteModel('Achievement'),
                migrations.DeleteModel('CivicActivity'),
                migrations.DeleteModel('CommunityCredit'),
                migrations.DeleteModel('UserCivicProfile'),
                migrations.DeleteModel('CivicLevel'),
            ],
        ),
        migrations.AlterField(
            'otpverification', 'purpose',
            models.CharField(
                choices=[
                    ('registration', 'Registration'),
                    ('password_reset', 'Password Reset'),
                ],
                max_length=20,
            ),
        ),
    ]
