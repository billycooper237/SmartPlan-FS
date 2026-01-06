import os
import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'smartplanu.settings')
django.setup()

from smartplanu.accounts.models import Filiere, User

for f in Filiere.objects.all():
    f.nombreEtudiants = User.objects.filter(filiere=f, role='etudiant').count()
    f.save()

print("Counts updated successfully.")
