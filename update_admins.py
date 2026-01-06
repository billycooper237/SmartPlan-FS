
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'smartplanu.settings')
django.setup()

from accounts.models import User

for user in User.objects.filter(role='administrateur'):
    user.is_staff = True
    user.save()
    print(f"User {user.email} updated.")
