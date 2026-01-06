from django.contrib.admin import AdminSite
from jazzmin.sites import JazzminAdminSite
from django.shortcuts import render
from accounts.models import User, Filiere, Journal
from emploi_du_temps.models import Campus, Cours
from reservation.models import Salle, Reservation
from datetime import datetime

from django.contrib.auth.models import User as AuthUser, Group as AuthGroup
from django.contrib.auth.admin import UserAdmin as AuthUserAdmin, GroupAdmin as AuthGroupAdmin

# Import Admin classes from accounts app
from accounts.admin import UserAdmin, FiliereAdmin, IndisponibiliteAdmin, JournalAdmin
from emploi_du_temps.admin import CampusAdmin, CoursAdmin # Import Admin classes from emploi_du_temps app
from reservation.admin import SalleAdmin, MaterielAdmin, ReservationAdmin # Import Admin classes from reservation app

class SmartPlanuAdminSite(JazzminAdminSite):
    site_header = "SmartPlanU Administration"
    site_title = "SmartPlanU Admin Portal"
    index_title = "Bienvenue sur le Tableau de Bord SmartPlanU"

    def index(self, request, extra_context=None):
        if extra_context is None:
            extra_context = {}

        # Calculate total counts
        total_students = User.objects.filter(role='etudiant').count()
        total_teachers = User.objects.filter(role='enseignant').count()
        total_salles = Salle.objects.count()
        total_cours = Cours.objects.count()
        total_reservations = Reservation.objects.count()
        total_filieres = Filiere.objects.count()
        total_campus = Campus.objects.count()
        total_incidents = Journal.objects.count()

        extra_context.update({
            'stats': {
                'etudiants': total_students,
                'enseignants': total_teachers,
                'salles': total_salles,
                'cours': total_cours,
                'reservations': total_reservations,
                'filieres': total_filieres,
                'campus': total_campus,
                'incidents': total_incidents,
            },
            'current_date': datetime.now().strftime("%d/%m/%Y %H:%M"),
        })

        return super().index(request, extra_context)

# Register default Django auth models
smartplanu_admin_site.register(AuthUser, AuthUserAdmin)
smartplanu_admin_site.register(AuthGroup, AuthGroupAdmin)

smartplanu_admin_site = SmartPlanuAdminSite(name='smartplanu_admin')

# Register models from accounts app
smartplanu_admin_site.register(User, UserAdmin)
smartplanu_admin_site.register(Filiere, FiliereAdmin)
smartplanu_admin_site.register(Indisponibilite, IndisponibiliteAdmin)
smartplanu_admin_site.register(Journal, JournalAdmin)

# Register models from emploi_du_temps app
smartplanu_admin_site.register(Campus, CampusAdmin)
smartplanu_admin_site.register(Cours, CoursAdmin)

# Register models from reservation app
smartplanu_admin_site.register(Salle, SalleAdmin)
smartplanu_admin_site.register(Materiel, MaterielAdmin)
smartplanu_admin_site.register(Reservation, ReservationAdmin)

