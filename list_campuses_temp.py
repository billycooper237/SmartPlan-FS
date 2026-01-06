import os
import django

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'smartplanu.settings')
try:
    django.setup()
except Exception as e:
    print(f"Error setting up Django: {e}")
    # Exit if Django setup fails
    exit()

from emploi_du_temps.models import Campus

def list_campuses():
    print("--- Campuses in database ---")
    campuses = Campus.objects.all()
    if not campuses.exists():
        print("No campuses found.")
        return

    for campus in campuses:
        print(f"  - Name: \"{campus.nom}\", Current Localisation: \"{campus.localisation}\"")
    print("--------------------------")

if __name__ == "__main__":
    list_campuses()
