from django.shortcuts import render
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import user_passes_test
from accounts.models import User,Filiere
from emploi_du_temps.models import Cours, Campus
from reservation.models import Salle, Materiel, Reservation
# Custom test for admin user
def is_admin(user):
    return user.is_authenticated and user.is_admin_user
from django.db.models import Count, Q, Sum, F
from django.apps import apps
import json
from datetime import datetime, timedelta
from django.utils import timezone
from django.http import JsonResponse # Added JsonResponse

# Helper function to get models


@user_passes_test(is_admin)
def admin_dashboard(request):
    total_salle = Salle.objects.count()
    total_materiel = Materiel.objects.count()
    total_campus = Campus.objects.count()
    total_filiere = Filiere.objects.count()
    total_reservation = Reservation.objects.count()
    total_cours = Cours.objects.count()
    total_enseignants = User.objects.filter(role='enseignant').count()
    total_etudiants = User.objects.filter(role='etudiant').count()

    context = {
        'total_salle':total_salle,
        'total_filiere': total_filiere,
        'total_materiel': total_materiel,
        'total_campus': total_campus,
        'total_reservation': total_reservation,
        'total_cours': total_cours,
        'total_enseignants': total_enseignants,
        'total_etudiants': total_etudiants,
        'page_title': "Tableau de Bord Temps Réel",
        'current_date': timezone.now().strftime("%d/%m/%Y %H:%M"),
    }
    return render(request, 'admin/index.html', context)
    

