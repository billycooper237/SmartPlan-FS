

from django.shortcuts import render, redirect,get_object_or_404
from django.urls import reverse
from django.contrib.auth.decorators import login_required
from django.contrib import messages
import tempfile
from datetime import date, datetime, time
import json
from django.contrib import messages
from django.http import HttpResponse, Http404
from django.utils import timezone
from datetime import datetime
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from io import BytesIO
from collections import defaultdict

from accounts.models import User, Filiere
from emploi_du_temps.models import UniteEnseignement, Enseignement, Emplois
from reservation.models import Salle, Materiel, Reservation
# Assuming these models are correctly defined and accessible
from accounts.models import User, Filiere , EmailLog , Incident , Indisponibilite
from emploi_du_temps.models import Campus, Enseignement, UniteEnseignement,Emplois
from reservation.models import Reservation, Salle, Materiel
from .decorateur import admin_required, teacher_required, student_required

# Existing imports (consolidated and cleaned up)
from django.contrib.admin.views.decorators import staff_member_required
from urllib import request
from django.contrib.auth.decorators import user_passes_test
from django.db import IntegrityError
import os
import pandas as pd
from django.http import HttpResponse, JsonResponse
from django.conf import settings
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether, Image
from io import BytesIO
from django.views.decorators.http import require_http_methods 
from django.utils import timezone
from django.utils.encoding import smart_str
from django.utils import timezone 
from django.contrib.auth.hashers import make_password
from django.core.exceptions import ValidationError
from django.contrib.auth.password_validation import validate_password
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.lib.pagesizes import letter
from django.db.models import Q, Count, Prefetch, Sum , Max
from reportlab.pdfgen import canvas
from reportlab.lib.units import cm
from reportlab.lib.pagesizes import A4, landscape, letter, legal
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle
from django.db import models 
from reportlab.lib.enums import TA_CENTER, TA_RIGHT, TA_LEFT
from django.contrib.staticfiles import finders
from PIL import Image as PILImage
import base64
from django.views.decorators.http import require_POST
from reportlab.graphics.shapes import Drawing, Line
from django.db.models.functions import TruncWeek, TruncMonth
from datetime import timedelta
from django.http import JsonResponse



def acceuil(request):
    return render(request, 'acceuil.html')

@user_passes_test(lambda u: u.is_superuser or u.role == 'administrateur')


# +++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
@login_required
@admin_required
def page_administrateur(request):
    # Calcul des statistiques principales
    total_enseignant = User.objects.filter(role='enseignant').count()
    total_etudiants = User.objects.filter(role='etudiant').count()
    total_salle = Salle.objects.count()
    total_cours = UniteEnseignement.objects.count()
    total_materiel = Materiel.objects.count()
    total_filiere = Filiere.objects.count()
    total_campus = Campus.objects.count()
    total_reservation = Reservation.objects.count()
    total_reservation_valide = Reservation.objects.filter(statut=True).count()
    total_incidents = Incident.objects.count()
    total_indisponibilite = Indisponibilite.objects.count()
    total_emails = EmailLog.objects.count()
    
    # Calcul des conflits (réservations qui se chevauchent)
    total_conflits = 0
    reservations = Reservation.objects.all()
    for reservation in reservations:
        conflits = Reservation.objects.filter(
            salle=reservation.salle,
            date_reservation=reservation.date_reservation,
            heure_debut__lt=reservation.heure_fin,
            heure_fin__gt=reservation.heure_debut
        ).exclude(id=reservation.id).count()
        total_conflits += conflits

    # Occupation des salles par campus (calcul précis)
    occupation_campus_data = []
    for campus in Campus.objects.all():
        salles_campus = Salle.objects.filter(campus=campus)
        total_duree_semaine_disponible_campus = 0
        total_duree_totale_reservee_campus = 0
        
        for salle in salles_campus:
            # Calcul de la durée totale disponible par semaine (heures)
            duree_journee = (salle.horaire_fermeture.hour - salle.horaire_ouverture.hour) + \
                           (salle.horaire_fermeture.minute - salle.horaire_ouverture.minute) / 60.0
            duree_semaine_disponible = duree_journee * 5  # 5 jours par semaine
            total_duree_semaine_disponible_campus += duree_semaine_disponible
            
            # Calcul de la durée totale réservée
            reservations_salle = Reservation.objects.filter(salle=salle, statut=True)
            emplois_salle = Emplois.objects.filter(salle=salle)
            
            duree_totale_reservee_salle = 0
            
            # Durée des réservations
            for reservation in reservations_salle:
                duree_reservation = (reservation.heure_fin.hour - reservation.heure_debut.hour) + \
                                   (reservation.heure_fin.minute - reservation.heure_debut.minute) / 60.0
                duree_totale_reservee_salle += duree_reservation
            
            # Durée des emplois du temps
            for emploi in emplois_salle:
                duree_totale_reservee_salle += emploi.duree_creneau
            
            total_duree_totale_reservee_campus += duree_totale_reservee_salle

        if total_duree_semaine_disponible_campus > 0:
            taux_moyen_campus = (total_duree_totale_reservee_campus / total_duree_semaine_disponible_campus) * 100
        else:
            taux_moyen_campus = 0

        occupation_campus_data.append({
            'campus': campus.nom,
            'taux_occupation': round(taux_moyen_campus, 1),
            'nb_salles': salles_campus.count()
        })

    # Répartition étudiants par filière (regroupement par nom)
    filieres_grouped = Filiere.objects.values('nom').annotate(
        total_etudiants=Sum('nombre_etudiants')
    ).filter(total_etudiants__gt=0).order_by('-total_etudiants')
    
    total_etudiants_toutes_filieres = sum([f['total_etudiants'] for f in filieres_grouped])
    
    etudiants_par_filiere_data = []
    if total_etudiants_toutes_filieres > 0:
        for filiere in filieres_grouped:
            pourcentage = (filiere['total_etudiants'] / total_etudiants_toutes_filieres) * 100
            etudiants_par_filiere_data.append({
                'nom': filiere['nom'],
                'pourcentage': round(pourcentage, 1),
                'total_etudiants': filiere['total_etudiants']
            })

    # Taux d'occupation des salles par campus (pour le graphique à barres)
    campus_occupation_data = []
    
    # Get counts of distinct scheduled rooms per campus
    scheduled_rooms_per_campus = {
        item['salle__campus']: item['total_salles_utilisees']
        for item in Emplois.objects.values('salle__campus').annotate(
            total_salles_utilisees=Count('salle', distinct=True)
        )
    }
    
    for campus in Campus.objects.all():
        nb_salles_utilisees = scheduled_rooms_per_campus.get(campus, 0)
        total_salles_campus = Salle.objects.filter(campus=campus).count()
        
        taux_occupation = (nb_salles_utilisees / max(total_salles_campus, 1)) * 100
        campus_occupation_data.append({
            'campus': campus.nom,
            'taux_occupation': round(taux_occupation, 1)
        })

    # Distribution des salles programmées par campus (pour le graphique en secteurs)
    campus_distribution_data = []
    
    # Get all campuses
    all_campuses_dict = {campus.nom: {'nb_salles_programmees': 0} for campus in Campus.objects.all()}

    # Get scheduled rooms per campus
    salles_par_campus_query = Emplois.objects.values('salle__campus__nom').annotate(
        nb_salles_programmees=Count('salle', distinct=True)
    )
    
    # Update all_campuses_dict with actual scheduled room counts
    for item in salles_par_campus_query:
        campus_nom = item['salle__campus__nom']
        if campus_nom in all_campuses_dict: # Ensure campus exists in our initial list
            all_campuses_dict[campus_nom]['nb_salles_programmees'] = item['nb_salles_programmees']

    total_salles_programmees_tous_campus = sum(item['nb_salles_programmees'] for item in all_campuses_dict.values())

    if total_salles_programmees_tous_campus > 0:
        for campus_nom, data in all_campuses_dict.items():
            pourcentage = (data['nb_salles_programmees'] / total_salles_programmees_tous_campus) * 100
            campus_distribution_data.append({
                'campus': campus_nom,
                'pourcentage': round(pourcentage, 1)
            })
    else: # If no rooms are scheduled at all, display all campuses with 0%
        for campus_nom in all_campuses_dict.keys():
            campus_distribution_data.append({
                'campus': campus_nom,
                'pourcentage': 0.0
            })

    # Sort the data by campus name for consistent display
    campus_distribution_data = sorted(campus_distribution_data, key=lambda x: x['campus'])
    # Évolution des réservations et conflits (30 derniers jours)
    date_fin = timezone.now().date()
    date_debut = date_fin - timedelta(days=29)
    dates_range = [date_debut + timedelta(days=i) for i in range(30)]
    
    reservations_par_jour_list = []
    conflits_par_jour_list = []

    for current_date in dates_range:
        # Compter les réservations pour le jour courant (basé sur la date de réservation)
        reservations_ce_jour = Reservation.objects.filter(date_reservation=current_date)
        reservations_par_jour_list.append({'date': current_date, 'count': reservations_ce_jour.count()})

        # Détecter et compter les conflits réels pour le jour courant
        conflict_ids_today = set()
        for res in reservations_ce_jour:
            is_conflict = reservations_ce_jour.filter(
                salle=res.salle,
                heure_debut__lt=res.heure_fin,
                heure_fin__gt=res.heure_debut
            ).exclude(pk=res.pk).exists()
            if is_conflict:
                conflict_ids_today.add(res.id)
        
        conflits_par_jour_list.append({'date': current_date, 'count': len(conflict_ids_today)})

    # Renommer pour correspondre au template
    reservations_par_jour = reservations_par_jour_list
    conflits_par_jour = conflits_par_jour_list

    # Charge horaire des enseignants (Top 10)
    charge_enseignants = User.objects.filter(role='enseignant').annotate(
        total_heures=Sum('enseignements__volume_horaire'),
        heures_planifiees=Sum('enseignements__volume_horaire_planifie')
    ).exclude(total_heures=None).order_by('-total_heures')[:10]

    # Répartition du matériel par type
    materiel_par_type = list(Materiel.objects.values('type_materiel').annotate(
        total=Count('id'),
        quantite_totale=Sum('quantite')
    ).order_by('-total'))

    # CORRECTION : Méthode simplifiée pour éviter les problèmes de timezone
    # Emplois par mois (12 derniers mois)
    emplois_par_mois = []
    today = timezone.now()
    
    for i in range(12):
        # Calculer le mois et l'année
        month = today.month - i
        year = today.year
        if month <= 0:
            month += 12
            year -= 1
        
        # Compter les emplois pour ce mois/année sans utiliser extra()
        month_start = timezone.make_aware(datetime(year, month, 1))
        if month == 12:
            month_end = timezone.make_aware(datetime(year + 1, 1, 1))
        else:
            month_end = timezone.make_aware(datetime(year, month + 1, 1))
        
        count = Emplois.objects.filter(
            created_at__gte=month_start,
            created_at__lt=month_end
        ).count()
        
        emplois_par_mois.append({
            'year': year,
            'month': month,
            'count': count
        })
    
    # Inverser pour avoir l'ordre chronologique
    emplois_par_mois = list(reversed(emplois_par_mois))

    # CORRECTION : Inscriptions par mois (12 derniers mois)
    inscriptions_par_mois = []
    
    for i in range(12):
        # Calculer le mois et l'année
        month = today.month - i
        year = today.year
        if month <= 0:
            month += 12
            year -= 1
        
        # Compter les inscriptions pour ce mois/année sans utiliser extra()
        month_start = timezone.make_aware(datetime(year, month, 1))
        if month == 12:
            month_end = timezone.make_aware(datetime(year + 1, 1, 1))
        else:
            month_end = timezone.make_aware(datetime(year, month + 1, 1))
        
        count = User.objects.filter(
            role='etudiant',
            date_joined__gte=month_start,
            date_joined__lt=month_end
        ).count()
        
        inscriptions_par_mois.append({
            'year': year,
            'month': month,
            'count': count
        })
    
    # Inverser pour avoir l'ordre chronologique
    inscriptions_par_mois = list(reversed(inscriptions_par_mois))

    # Salles les plus programmées (Top 10)
    salles_utilisees = []
    for salle in Salle.objects.all():
        # Calcul similaire à l'occupation par campus
        duree_journee = (salle.horaire_fermeture.hour - salle.horaire_ouverture.hour) + \
                       (salle.horaire_fermeture.minute - salle.horaire_ouverture.minute) / 60.0
        duree_semaine_disponible = duree_journee * 5
        
        reservations_salle = Reservation.objects.filter(salle=salle, statut=True)
        emplois_salle = Emplois.objects.filter(salle=salle)
        
        duree_totale_reservee = 0
        for reservation in reservations_salle:
            duree_reservation = (reservation.heure_fin.hour - reservation.heure_debut.hour) + \
                               (reservation.heure_fin.minute - reservation.heure_debut.minute) / 60.0
            duree_totale_reservee += duree_reservation
        
        for emploi in emplois_salle:
            duree_totale_reservee += emploi.duree_creneau
        
        taux_occupation = (duree_totale_reservee / max(duree_semaine_disponible, 1)) * 100
        nb_reservations = reservations_salle.count() + emplois_salle.count()
        
        salles_utilisees.append({
            'salle': salle,
            'taux_occupation': round(taux_occupation, 1),
            'nb_reservations': nb_reservations
        })
    
    salles_utilisees = sorted(salles_utilisees, key=lambda x: x['taux_occupation'], reverse=True)[:10]

    # Enseignants les plus programmés (Top 10)
    enseignants_actifs = User.objects.filter(role='enseignant').annotate(
        total_heures=Sum('enseignements__volume_horaire'),
        heures_planifiees=Sum('enseignements__volume_horaire_planifie'),
        nb_reservations=Count('reservations_enseignees')
    ).exclude(total_heures=None).order_by('-total_heures')[:10]

    # Données pour les emails envoyés
    emails_par_type = EmailLog.objects.values('type').annotate(
        total=Count('id')
    ).order_by('-total')

    # Préparation des données pour les templates
    context = {
        # KPI Principaux
        'total_enseignant': total_enseignant,
        'total_etudiants': total_etudiants,
        'total_salle': total_salle,
        'total_cours': total_cours,
        'total_materiel': total_materiel,
        'total_filiere': total_filiere,
        'total_campus': total_campus,
        'total_reservation': total_reservation,
        'total_reservation_valide': total_reservation_valide,
        'total_incidents': total_incidents,
        'total_indisponibilite': total_indisponibilite,
        'total_conflits': total_conflits,
        'total_emails': total_emails,
        
        # Données pour les graphiques
        'occupation_campus_data': occupation_campus_data,
        'etudiants_par_filiere_data': etudiants_par_filiere_data,
        'campus_occupation_data': campus_occupation_data,
        'campus_distribution_data': campus_distribution_data,
        'reservations_par_jour': reservations_par_jour,
        'conflits_par_jour': conflits_par_jour,
        'charge_enseignants': charge_enseignants,
        'materiel_par_type': materiel_par_type,
        'emplois_par_mois': emplois_par_mois,
        'inscriptions_par_mois': inscriptions_par_mois,
        'salles_utilisees': salles_utilisees,
        'enseignants_actifs': enseignants_actifs,
        'emails_par_type': emails_par_type,
        
        # Totaux pour calculs
        'total_etudiants_toutes_filieres': total_etudiants_toutes_filieres,
    }

    return render(request, 'administrateur/index.html', context)
# ================================================ gestion des campus ==============================================
@login_required
def upload_campus(request):
    user = request.user
    if request.method == 'POST':
        fichier = request.FILES.get('file')
        if not fichier:
            messages.error(request, "Aucun fichier sélectionné.")
            return redirect("theme:visualiser_campus")
        
        if not (fichier.name.endswith('.xls') or fichier.name.endswith('.xlsx')):
            messages.error(request, "Le fichier doit être au format Excel (.xls ou .xlsx).")
            return redirect("theme:visualiser_campus")
        
        nom_du_fichier = fichier.name
        nom_sans_ext = os.path.splitext(nom_du_fichier)[0].lower()

        # Section pour l'importation des campus
        if nom_sans_ext == 'campus':
            try:
                # Lire le fichier Excel
                df = pd.read_excel(fichier)
                
                # Vérifier que le fichier n'est pas vide
                if df.empty:
                    messages.error(request, "Le fichier Excel est vide.")
                    return redirect("theme:visualiser_campus")
                
                # Normaliser les noms de colonnes (minuscules, sans espaces, accents, etc.)
                df.columns = df.columns.astype(str).str.strip().str.lower()
                df.columns = df.columns.str.normalize('NFKD').str.encode('ascii', errors='ignore').str.decode('utf-8')
                
                # Dictionnaire de mapping des colonnes possibles
                colonnes_mapping = {
                    'nom': ['nom', 'name', 'campus', 'campusname', 'libelle', 'title', 'titulo'],
                    'localisation': ['localisation', 'location', 'lieu', 'ville', 'address', 'adresse', 'place', 'ubicacion', 'posicion']
                }
                
                # Trouver les colonnes correspondantes
                colonnes_correspondantes = {}
                colonnes_disponibles = list(df.columns)
                
                for colonne_standard, variations in colonnes_mapping.items():
                    colonne_trouvee = None
                    for variation in variations:
                        if variation in colonnes_disponibles:
                            colonne_trouvee = variation
                            break
                    
                    if colonne_trouvee:
                        colonnes_correspondantes[colonne_standard] = colonne_trouvee
                        colonnes_disponibles.remove(colonne_trouvee)
                    else:
                        # Si aucune correspondance exacte, chercher une correspondance partielle
                        for col in colonnes_disponibles:
                            for variation in variations:
                                if variation in col:
                                    colonnes_correspondantes[colonne_standard] = col
                                    colonnes_disponibles.remove(col)
                                    break
                            if colonne_standard in colonnes_correspondantes:
                                break
                
                # Vérifier que les colonnes obligatoires sont présentes
                if 'nom' not in colonnes_correspondantes:
                    messages.error(request, "Colonne 'nom' manquante. Les noms acceptés sont: " + ", ".join(colonnes_mapping['nom']))
                    return redirect("theme:visualiser_campus")
                
                # Renommer les colonnes pour utiliser les noms standardisés
                df_renamed = df.rename(columns={v: k for k, v in colonnes_correspondantes.items()})
                
                # Si localisation n'est pas trouvée, créer une colonne vide
                if 'localisation' not in df_renamed.columns:
                    df_renamed['localisation'] = ''
                
                campus_importes = 0
                campus_existants = 0
                erreurs = 0
                details_erreurs = []
                
                for idx, row in df_renamed.iterrows():
                    try:
                        # Récupérer les valeurs en fonction des colonnes standardisées
                        nom = str(row.get('nom', '')).strip()
                        
                        # Ignorer les lignes vides ou sans nom
                        if not nom or pd.isna(nom) or nom == 'nan':
                            continue
                        
                        localisation = str(row.get('localisation', '')).strip()
                        if pd.isna(localisation) or localisation == 'nan':
                            localisation = ''
                        
                        # Créer ou mettre à jour le campus
                        obj, created = Campus.objects.update_or_create(
                            nom=nom,
                            defaults={'localisation': localisation}
                        )
                        
                        if created:
                            campus_importes += 1
                        else:
                            campus_existants += 1
                            
                    except Exception as e:
                        erreurs += 1
                        details_erreurs.append(f"Ligne {idx+2}: {str(e)}")
                        print(f"Erreur ligne {idx+2}: {str(e)}")
                
                # Messages de résultat
                if campus_importes > 0:
                    messages.success(request, f"{campus_importes} campus importés avec succès.")
                if campus_existants > 0:
                    messages.info(request, f"{campus_existants} campus existants mis à jour.")
                if erreurs > 0:
                    messages.warning(request, f"{erreurs} lignes n'ont pas pu être importées.")
                    
                    # Pour le débogage, afficher quelques erreurs
                    if details_erreurs and len(details_erreurs) > 0:
                        erreurs_a_afficher = details_erreurs[:3]  # Afficher seulement les 3 premières erreurs
                        for err in erreurs_a_afficher:
                            messages.warning(request, err)
                        if len(details_erreurs) > 3:
                            messages.warning(request, f"... et {len(details_erreurs) - 3} autres erreurs.")
                
                return redirect("theme:visualiser_campus")
                
            except Exception as e:
                error_msg = f"Erreur lors de la lecture du fichier: {str(e)}"
                print(error_msg)
                messages.error(request, error_msg)
                return redirect("theme:visualiser_campus")
        else:
            messages.error(request, "Le fichier excel doit être nommé 'campus.xlsx' ou 'campus.xls'.")
            return redirect("theme:visualiser_campus")

    return redirect("theme:visualiser_campus")


@login_required
@admin_required
def visualiser_campus(request):
    search_query = ''
    if request.method == 'POST':
        if 'create' in request.POST:
            nom = request.POST.get('nom')
            localisation = request.POST.get('localisation')
            try:
                Campus.objects.create(nom=nom, localisation=localisation)
                messages.success(request, 'Campus ajouté avec succès !')
            except IntegrityError:
                messages.error(request, 'Un campus avec ce nom existe déjà.')
            return redirect('theme:visualiser_campus')
        
        elif 'update' in request.POST:
            campus_id = request.POST.get('id')
            nom = request.POST.get('nom')
            localisation = request.POST.get('localisation')
            campus = Campus.objects.get(id=campus_id)
            campus.nom = nom
            campus.localisation = localisation
            campus.save()
            messages.success(request, 'Campus mis à jour avec succès !')
            return redirect('theme:visualiser_campus')
        
        elif 'delete' in request.POST:
            campus_id = request.POST.get('id')
            Campus.objects.get(id=campus_id).delete()
            messages.success(request, 'Campus supprimé avec succès !')
            return redirect('theme:visualiser_campus')
        
        elif 'search' in request.POST:
            search_query = request.POST.get('query', '')
            campus_list = Campus.objects.filter(
                Q(nom__icontains=search_query) | Q(localisation__icontains=search_query)
            )
    else:
        campus_list = Campus.objects.all()

    total_campus = Campus.objects.count()
    total_etudiants = User.objects.filter(role='etudiant').count()

    context = {
        'campus': campus_list,
        'total_campus': total_campus,
        'total_etudiants': total_etudiants,
        'search_query': search_query,
    }
    return render(request, 'administrateur/campus/visualiser_campus.html', context)


def _add_logo_to_pdf(story, styles, info_style, sub_institution_style):
    try:
        logo_path = None
        possible_paths = [
            os.path.join(settings.BASE_DIR, 'public', 'static', 'img', 'logo.png'),
            os.path.join(settings.STATIC_ROOT, 'img', 'logo.png'),
            os.path.join(settings.BASE_DIR, 'static', 'img', 'logo.png'),
        ]
        
        if hasattr(settings, 'STATICFILES_DIRS'):
            for static_dir in settings.STATICFILES_DIRS:
                possible_paths.append(os.path.join(static_dir, 'img', 'logo.png'))
        
        for path in possible_paths:
            if os.path.exists(path):
                logo_path = path
                break
        
        if logo_path:
            logo = Image(logo_path, width=2.5*cm, height=1.5*cm)
            logo.hAlign = 'CENTER'
            logo.keepAspectRatio = True
            story.append(logo)
            story.append(Spacer(1, 0.5*cm))
        else:
            story.append(Paragraph("Logo non disponible", sub_institution_style))
            story.append(Spacer(1, 0.5*cm))
            
    except Exception as e:
        error_msg = Paragraph(f"Erreur lors du chargement du logo: {str(e)}", info_style)
        story.append(error_msg)
        print(f"Erreur lors du traitement de l'image: {e}")


@admin_required
@login_required
def export_pdf_campus(request):
    """
    Fonction pour exporter la liste des campus en PDF
    Conforme aux standards de la Faculté des Sciences de l'Université de Douala
    """
    # Récupérer tous les campus
    campus_list = Campus.objects.all().order_by('nom')
    
    # Créer la réponse HTTP pour le PDF
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = 'attachment; filename="liste_campus_faculte_sciences.pdf"'
    
    # Créer un buffer pour le PDF
    buffer = BytesIO()
    
    # Créer le document PDF
    doc = SimpleDocTemplate(buffer, pagesize=A4, 
                          rightMargin=2*cm, leftMargin=2*cm, 
                          topMargin=2*cm, bottomMargin=2*cm)
    
    # Obtenir les styles par défaut
    styles = getSampleStyleSheet()
    
    # Définir une couleur bleue plus vive
    VIVID_BLUE = colors.HexColor('#0055A4')
    

    # --- Styles personnalisés ---
    institution_style = ParagraphStyle(
        'InstitutionStyle',
        parent=styles['Normal'],
        fontSize=12,
        alignment=TA_CENTER,
        spaceAfter=4,
        fontName='Helvetica-Bold',
        textColor=colors.black
    )
    
    sub_institution_style = ParagraphStyle(
        'SubInstitutionStyle',
        parent=styles['Normal'],
        fontSize=11,
        alignment=TA_CENTER,
        spaceAfter=15,
        fontName='Helvetica',
        textColor=colors.darkgrey
    )
    
    title_style = ParagraphStyle(
        'TitleStyle',
        parent=styles['Heading1'],
        fontSize=16,
        alignment=TA_CENTER,
        spaceAfter=20,
        spaceBefore=15,
        fontName='Helvetica-Bold',
        textColor=VIVID_BLUE,
    )
    
    info_style = ParagraphStyle(
        'InfoStyle',
        parent=styles['Normal'],
        fontSize=9,
        alignment=TA_RIGHT,
        spaceAfter=15,
        fontName='Helvetica-Oblique',
        textColor=colors.dimgrey
    )
    
    
    # Style pour les cellules du tableau
    table_header_style = ParagraphStyle(
        'TableHeaderStyle',
        parent=styles['Normal'],
        fontSize=11,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold',
        textColor=colors.white,
        spaceBefore=6,
        spaceAfter=6
    )
    
    table_cell_style = ParagraphStyle(
        'TableCellStyle',
        parent=styles['Normal'],
        fontSize=10,
        alignment=TA_CENTER,
        fontName='Helvetica',
        textColor=colors.darkslategray,
        spaceBefore=4,
        spaceAfter=4,
        leftIndent=4,
        rightIndent=4
    )
    
    # --- Contenu du document ---
    story = []
    
    # 1. Logo de l'université (placé en premier)
    try:
        logo_path = None
        possible_paths = [
            os.path.join(settings.BASE_DIR, 'public', 'static', 'img', 'logo.png'),
            os.path.join(settings.STATIC_ROOT, 'img', 'logo.png'),
            os.path.join(settings.BASE_DIR, 'static', 'img', 'logo.png'),
        ]
        
        if hasattr(settings, 'STATICFILES_DIRS'):
            for static_dir in settings.STATICFILES_DIRS:
                possible_paths.append(os.path.join(static_dir, 'img', 'logo.png'))
        
        for path in possible_paths:
            if os.path.exists(path):
                logo_path = path
                break
        
        if logo_path:
            logo = Image(logo_path, width=150, height=50)
            logo.hAlign = 'CENTER'
            logo.keepAspectRatio = True
            story.append(logo)
            story.append(Spacer(1, 0.5*cm))
        else:
            story.append(Paragraph("Logo non disponible", sub_institution_style))
            story.append(Spacer(1, 0.5*cm))
            
    except Exception as e:
        error_msg = Paragraph(f"Erreur logo: {str(e)}", info_style)
        story.append(error_msg)
        print(f"Erreur lors du traitement de l'image: {e}")

    # 2. En-tête officiel de l'institution
    story.append(Paragraph("RÉPUBLIQUE DU CAMEROUN", institution_style))
    story.append(Paragraph("Paix - Travail - Patrie", sub_institution_style))
    story.append(Paragraph("UNIVERSITÉ DE DOUALA", institution_style))
    story.append(Paragraph("FACULTÉ DES SCIENCES", institution_style))
    story.append(Spacer(1, 0.5*cm))
    
    # 3. Titre du document
    title = Paragraph("LISTE OFFICIELLE DES CAMPUS", title_style)
    story.append(title)
    
    # 4. Informations de génération
    date_str = datetime.now().strftime("%d/%m/%Y à %H:%M")
    info_text = Paragraph(f"Document généré le {date_str}", info_style)
    story.append(info_text)
    story.append(Spacer(1, 0.8*cm))
    
    # 5. Tableau des campus avec design amélioré
    if campus_list:
        # En-têtes du tableau
        table_data = [
            [
                Paragraph("NOM DU CAMPUS", table_header_style),
                Paragraph("LOCALISATION", table_header_style)
            ]
        ]
        
        # Données du tableau
        for campus in campus_list:
            table_data.append([
                Paragraph(campus.nom, table_cell_style),
                Paragraph(campus.localisation or 'Non spécifiée', table_cell_style)
            ])
        
        # Créer le tableau avec largeurs optimisées
        campus_table = Table(table_data, colWidths=[8*cm, 9*cm])
        
        # Style du tableau
        campus_table.setStyle(TableStyle([
            # En-têtes - Style institutionnel
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a365d')),  # Bleu institutionnel
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 10),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('TOPPADDING', (0, 0), (-1, 0), 12),
            
            # Données - Style professionnel
            ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 1), (-1, -1), 9),
            ('BACKGROUND', (0, 1), (-1, -1), colors.white),
            ('TEXTCOLOR', (0, 1), (-1, -1), colors.HexColor('#2d3748')),
            ('ALIGN', (0, 1), (0, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            
            # Bordures professionnelles
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
            ('LINEBELOW', (0, 0), (-1, 0), 2, colors.HexColor('#1a365d')),
        ]))
        
        # Ajouter l'alternance de couleurs pour les lignes
        for i in range(1, len(table_data)):
            if i % 2 == 0:  # Lignes paires
                campus_table.setStyle(TableStyle([
                    ('BACKGROUND', (0, i), (-1, i), colors.HexColor('#f7fafc')),
                ]))
        
        # Ajouter le tableau à l'histoire
        story.append(campus_table)
        story.append(Spacer(1, 0.8*cm))
        
        
        
    else:
        # Message si aucun campus
        no_data_style = ParagraphStyle(
            'NoDataStyle',
            parent=styles['Normal'],
            fontSize=12,
            alignment=TA_CENTER,
            fontName='Helvetica-Oblique',
            textColor=colors.red,
            borderWidth=1,
        )
        no_data_text = Paragraph("AUCUN CAMPUS À EXPORTER", no_data_style)
        story.append(no_data_text)
        story.append(Spacer(1, 1*cm))
    
    
    
    # Construire le PDF
    doc.build(story)
    
    pdf = buffer.getvalue()
    buffer.close()
    
    response.write(pdf)
    return response
# Vue Django pour utiliser la fonction améliorée


@require_http_methods(["GET"])
def exporter_campus_pdf(request):
    """
    Vue Django pour générer le PDF des campus
    Version améliorée conforme aux standards de la Faculté des Sciences
    """
    try:
        return export_pdf_campus(request)
    except Exception as e:
        # Log de l'erreur pour le débogage
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Erreur lors de la génération du PDF des campus: {str(e)}")
        
        return HttpResponse(
            f"Erreur lors de la génération du PDF: {str(e)}", 
            status=500,
            content_type='text/plain; charset=utf-8'
        )


# Imports nécessaires à ajouter en haut du fichier


# ================================================================================================================================
#=========== importation des filieres ===========================================
#                            import des filieres                                                    #
#=================================================================================
@login_required
def upload_filiere(request):
    user = request.user
    if request.method == 'POST':
        fichier = request.FILES.get('file')
        if not fichier:
            messages.error(request, "Aucun fichier sélectionné.")
            return redirect("theme:visualiser_filiere")  # Rediriger vers la vue des filières

        if not (fichier.name.endswith('.xls') or fichier.name.endswith('.xlsx')):
            messages.error(request, "Le fichier doit être au format Excel (.xls ou .xlsx).")
            return redirect("theme:visualiser_filiere")
        
        nom_du_fichier = fichier.name
        nom_sans_ext = os.path.splitext(nom_du_fichier)[0].lower()

        # Section pour l'importation des filières
        if nom_sans_ext == 'filieres':
            try:
                # Lire le fichier Excel
                df = pd.read_excel(fichier)
                
                # Vérifier que le fichier n'est pas vide
                if df.empty:
                    messages.error(request, "Le fichier Excel est vide.")
                    return redirect("theme:visualiser_filiere")

                # Normaliser les noms de colonnes (minuscules, sans espaces, accents, etc.)
                df.columns = df.columns.astype(str).str.strip().str.lower()
                df.columns = df.columns.str.normalize('NFKD').str.encode('ascii', errors='ignore').str.decode('utf-8')
                
                # Dictionnaire de mapping des colonnes possibles
                colonnes_mapping = {
                    'nom': ['nom', 'name', 'filiere', 'specialite', 'program', 'programme'],
                    'description': ['description', 'desc', 'detail', 'details', 'presentation'],
                    'cycle': ['cycle', 'niveau_cycle', 'level', 'niveau', 'cycle_etude'],
                    'niveau': ['niveau', 'niveau_etude', 'grade', 'level', 'year'],
                    'nombre_etudiants': ['nombre_etudiants', 'effectif', 'nb_etudiants', 'students_count', 
                                       'effectif_etudiant', 'nombre_etudiant', 'effectif_total']
                }
                
                # Trouver les colonnes correspondantes
                colonnes_correspondantes = {}
                colonnes_disponibles = list(df.columns)
                
                for colonne_standard, variations in colonnes_mapping.items():
                    colonne_trouvee = None
                    for variation in variations:
                        if variation in colonnes_disponibles:
                            colonne_trouvee = variation
                            break
                    
                    if colonne_trouvee:
                        colonnes_correspondantes[colonne_standard] = colonne_trouvee
                        colonnes_disponibles.remove(colonne_trouvee)
                    else:
                        # Si aucune correspondance exacte, chercher une correspondance partielle
                        for col in colonnes_disponibles:
                            for variation in variations:
                                if variation in col:
                                    colonnes_correspondantes[colonne_standard] = col
                                    colonnes_disponibles.remove(col)
                                    break
                            if colonne_standard in colonnes_correspondantes:
                                break
                
                # Vérifier que les colonnes obligatoires sont présentes
                if 'nom' not in colonnes_correspondantes:
                    messages.error(request, "Colonne 'nom' manquante. Les noms acceptés sont: " + ", ".join(colonnes_mapping['nom']))
                    return redirect("theme:visualiser_filiere")

                # Renommer les colonnes pour utiliser les noms standardisés
                df_renamed = df.rename(columns={v: k for k, v in colonnes_correspondantes.items()})
                
                # Si les colonnes optionnelles ne sont pas trouvées, créer des colonnes vides
                for colonne in ['description', 'cycle', 'niveau', 'nombre_etudiants']:
                    if colonne not in df_renamed.columns:
                        df_renamed[colonne] = ''
                
                filieres_importees = 0
                filieres_existantes = 0
                erreurs = 0
                details_erreurs = []
                
                for idx, row in df_renamed.iterrows():
                    try:
                        # Récupérer les valeurs en fonction des colonnes standardisées
                        nom = str(row.get('nom', '')).strip()
                        
                        # Ignorer les lignes vides ou sans nom
                        if not nom or pd.isna(nom) or nom == 'nan':
                            continue
                        
                        description = str(row.get('description', '')).strip()
                        if pd.isna(description) or description == 'nan':
                            description = ''
                        
                        cycle = str(row.get('cycle', '')).strip()
                        if pd.isna(cycle) or cycle == 'nan':
                            cycle = ''
                        
                        niveau = str(row.get('niveau', '')).strip()
                        if pd.isna(niveau) or niveau == 'nan':
                            niveau = ''
                        
                        # Gestion du nombre d'étudiants (conversion en entier)
                        nombre_etudiants = row.get('nombre_etudiants', 0)
                        if pd.isna(nombre_etudiants):
                            nombre_etudiants = 0
                        else:
                            try:
                                nombre_etudiants = int(float(nombre_etudiants))
                            except (ValueError, TypeError):
                                nombre_etudiants = 0
                        
                        # Créer ou mettre à jour la filière
                        obj, created = Filiere.objects.update_or_create(
                            nom=nom,
                            defaults={
                                'description': description,
                                'cycle': cycle,
                                'niveau': niveau,
                                'nombre_etudiants': nombre_etudiants
                            }
                        )
                        
                        if created:
                            filieres_importees += 1
                        else:
                            filieres_existantes += 1
                            
                    except Exception as e:
                        erreurs += 1
                        details_erreurs.append(f"Ligne {idx+2}: {str(e)}")
                        print(f"Erreur ligne {idx+2}: {str(e)}")
                
                # Messages de résultat
                if filieres_importees > 0:
                    messages.success(request, f"{filieres_importees} filière(s) importée(s) avec succès.")
                if filieres_existantes > 0:
                    messages.info(request, f"{filieres_existantes} filière(s) existante(s) mise(s) à jour.")
                if erreurs > 0:
                    messages.warning(request, f"{erreurs} ligne(s) n'ont pas pu être importée(s).")
                    
                    # Pour le débogage, afficher quelques erreurs
                    if details_erreurs and len(details_erreurs) > 0:
                        erreurs_a_afficher = details_erreurs[:3]  # Afficher seulement les 3 premières erreurs
                        for err in erreurs_a_afficher:
                            messages.warning(request, err)
                        if len(details_erreurs) > 3:
                            messages.warning(request, f"... et {len(details_erreurs) - 3} autres erreurs.")

                return redirect("theme:visualiser_filiere")

            except Exception as e:
                error_msg = f"Erreur lors de la lecture du fichier: {str(e)}"
                print(error_msg)
                messages.error(request, error_msg)
                return redirect("theme:visualiser_filiere")
        else:
            messages.error(request, "Le fichier excel doit être nommé 'filieres.xlsx' ou 'filieres.xls'.")
            return redirect("theme:visualiser_filiere")

    return redirect("theme:visualiser_filiere")


@login_required
@admin_required
def visualiser_filiere(request):
    search_query = ''
    if request.method == 'POST':
        if 'add' in request.POST:
            nom = request.POST.get('nom')
            description = request.POST.get('description')
            cycle = request.POST.get('cycle')
            niveau = request.POST.get('niveau')
            nombre_etudiants = request.POST.get('nombre_etudiants')
            
            # Vérifier si une filière avec le même nom et le même niveau existe déjà
            if Filiere.objects.filter(nom=nom, niveau=niveau).exists():
                messages.error(request, 'Une filière avec ce nom et ce niveau existe déjà.')
            else:
                try:
                    Filiere.objects.create(
                        nom=nom, 
                        description=description, 
                        cycle=cycle, 
                        niveau=niveau, 
                        nombre_etudiants=nombre_etudiants
                    )
                    messages.success(request, 'Filière ajoutée avec succès !')
                except IntegrityError:
                    messages.error(request, 'Erreur lors de la création de la filière.')
            return redirect('theme:visualiser_filiere')
        
        elif 'update' in request.POST:
            filiere_id = request.POST.get('id')
            nom = request.POST.get('nom')
            description = request.POST.get('description')
            cycle = request.POST.get('cycle')
            niveau = request.POST.get('niveau')
            nombre_etudiants = request.POST.get('nombre_etudiants')
            
            try:
                filiere = Filiere.objects.get(id=filiere_id)
                
                # Vérifier si une autre filière avec le même nom et le même niveau existe déjà
                if Filiere.objects.filter(nom=nom, niveau=niveau).exclude(id=filiere_id).exists():
                    messages.error(request, 'Une autre filière avec ce nom et ce niveau existe déjà.')
                else:
                    filiere.nom = nom
                    filiere.description = description
                    filiere.cycle = cycle
                    filiere.niveau = niveau
                    filiere.nombre_etudiants = nombre_etudiants
                    filiere.save()
                    messages.success(request, 'Filière mise à jour avec succès !')
            except Filiere.DoesNotExist:
                messages.error(request, 'Filière non trouvée.')
            return redirect('theme:visualiser_filiere')
        
        elif 'delete' in request.POST:
            filiere_id = request.POST.get('id')
            try:
                Filiere.objects.get(id=filiere_id).delete()
                messages.success(request, 'Filière supprimée avec succès !')
            except Filiere.DoesNotExist:
                messages.error(request, 'Filière non trouvée.')
            return redirect('theme:visualiser_filiere')
        
        elif 'search' in request.POST:
            search_query = request.POST.get('query', '')
            filiere_list = Filiere.objects.filter(
                Q(nom__icontains=search_query) |
                Q(description__icontains=search_query) |
                Q(cycle__icontains=search_query) |
                Q(niveau__icontains=search_query)
            )
    else:
        filiere_list = Filiere.objects.all()

    total_filiere = Filiere.objects.count()
    total_etudiant = User.objects.filter(role='etudiant').count()

    context = {
        'filiere': filiere_list,
        'total_filiere': total_filiere,
        'total_etudiant': total_etudiant,
        'search_query': search_query,
    }
    return render(request, 'administrateur/filiere/visualiser_filiere.html', context)
@login_required
def export_pdf_filieres(request):
    """
    Fonction pour exporter la liste des filières en PDF
    Conforme aux standards de la Faculté des Sciences de l'Université de Douala
    """
    # Récupérer toutes les filières
    filieres_list = Filiere.objects.all().order_by('nom')
    
    # Créer la réponse HTTP pour le PDF
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = 'attachment; filename="liste_filieres_faculte_sciences.pdf"'
    
    # Créer un buffer pour le PDF
    buffer = BytesIO()
    
    # Créer le document PDF en mode paysage pour accommoder plus de colonnes
    doc = SimpleDocTemplate(buffer, pagesize=landscape(A4), 
                          rightMargin=1.5*cm, leftMargin=1.5*cm, 
                          topMargin=2*cm, bottomMargin=2*cm)
    
    # Obtenir les styles par défaut
    styles = getSampleStyleSheet()
    
    # Créer des styles personnalisés conformes aux standards universitaires
    # En-tête institutionnel
    institution_style = ParagraphStyle(
        'InstitutionStyle',
        parent=styles['Normal'],
        fontSize=14,
        alignment=TA_CENTER,
        spaceAfter=6,
        fontName='Helvetica-Bold',
        textColor=colors.HexColor('#1a365d')  # Bleu institutionnel
    )
    
    # Sous-titre institutionnel
    sub_institution_style = ParagraphStyle(
        'SubInstitutionStyle',
        parent=styles['Normal'],
        fontSize=12,
        alignment=TA_CENTER,
        spaceAfter=20,
        fontName='Helvetica',
        textColor=colors.HexColor('#2d3748')
    )
    
    # Titre du document
    title_style = ParagraphStyle(
        'TitleStyle',
        parent=styles['Heading1'],
        fontSize=18,
        alignment=TA_CENTER,
        spaceAfter=30,
        spaceBefore=20,
        fontName='Helvetica-Bold',
        textColor=colors.HexColor('#1a365d')
    )
    
    # Style pour les informations de génération
    info_style = ParagraphStyle(
        'InfoStyle',
        parent=styles['Normal'],
        fontSize=10,
        alignment=TA_RIGHT,
        spaceAfter=20,
        fontName='Helvetica-Oblique',
        textColor=colors.HexColor('#4a5568')
    )
    
    # Style pour le pied de page
    footer_style = ParagraphStyle(
        'FooterStyle',
        parent=styles['Normal'],
        fontSize=9,
        alignment=TA_CENTER,
        spaceBefore=30,
        fontName='Helvetica',
        textColor=colors.HexColor('#718096')
    )
    
    # Style pour les cellules de tableau
    table_header_style = ParagraphStyle(
        'TableHeaderStyle',
        parent=styles['Normal'],
        fontSize=10,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold',
        textColor=colors.white
    )
    
    table_cell_style = ParagraphStyle(
        'TableCellStyle',
        parent=styles['Normal'],
        fontSize=9,
        alignment=TA_LEFT,
        fontName='Helvetica',
        textColor=colors.HexColor('#2d3748')
    )
    
    # Contenu du document
    story = []
    
    # 1. Logo de l'université (placé en premier)
    try:
        logo_path = None
        possible_paths = [
            os.path.join(settings.BASE_DIR, 'public', 'static', 'img', 'logo.png'),
            os.path.join(settings.STATIC_ROOT, 'img', 'logo.png'),
            os.path.join(settings.BASE_DIR, 'static', 'img', 'logo.png'),
        ]
        
        if hasattr(settings, 'STATICFILES_DIRS'):
            for static_dir in settings.STATICFILES_DIRS:
                possible_paths.append(os.path.join(static_dir, 'img', 'logo.png'))
        
        for path in possible_paths:
            if os.path.exists(path):
                logo_path = path
                break
        
        if logo_path:
            logo = Image(logo_path, width=150, height=50)
            logo.hAlign = 'CENTER'
            logo.keepAspectRatio = True
            story.append(logo)
            story.append(Spacer(1, 0.5*cm))
        else:
            story.append(Paragraph("Logo non disponible", sub_institution_style))
            story.append(Spacer(1, 0.5*cm))
            
    except Exception as e:
        error_msg = Paragraph(f"Erreur logo: {str(e)}", info_style)
        story.append(error_msg)
        print(f"Erreur lors du traitement de l'image: {e}")

    # En-tête officiel de l'institution
    story.append(Paragraph("RÉPUBLIQUE DU CAMEROUN", institution_style))
    story.append(Paragraph("Paix - Travail - Patrie", sub_institution_style))
    story.append(Paragraph("UNIVERSITÉ DE DOUALA", institution_style))
    story.append(Paragraph("FACULTÉ DES SCIENCES", institution_style))
    story.append(Spacer(1, 0.5*cm))
    
    # Titre du document
    title = Paragraph("CATALOGUE DES FILIÈRES ACADÉMIQUES", title_style)
    story.append(title)
    
    # Informations de génération
    from datetime import datetime
    date_str = datetime.now().strftime("%d/%m/%Y à %H:%M")
    info_text = Paragraph(f"Document généré le {date_str}", info_style)
    story.append(info_text)
    story.append(Spacer(1, 0.8*cm))
    
    # Tableau des filières avec style professionnel
    if filieres_list:
        # Préparer les données du tableau
        table_data = [['NOM DE LA FILIÈRE', 'DESCRIPTION', 'CYCLE', 'NIVEAU', 'EFFECTIF']]
        
        for index, filiere in enumerate(filieres_list, start=1):
            # Limiter la longueur de la description pour le tableau
            description = filiere.description
            if description and len(description) > 100:
                description = description[:97] + '...'
            
            table_data.append([
                filiere.nom,
                description or 'Non spécifiée',
                filiere.cycle or 'Non spécifié',
                filiere.niveau or 'Non spécifié',
                str(filiere.nombre_etudiants) if filiere.nombre_etudiants else '0'
            ])
        
        # Créer le tableau avec largeurs optimisées pour le format paysage
        col_widths = [4.5*cm, 6*cm, 2.5*cm, 2.5*cm, 2*cm]
        filieres_table = Table(table_data, colWidths=col_widths)
        
        # Style du tableau conforme aux standards universitaires
        filieres_table.setStyle(TableStyle([
            # En-têtes - Style institutionnel
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a365d')),  # Bleu institutionnel
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 10),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('TOPPADDING', (0, 0), (-1, 0), 12),
            
            # Données - Style professionnel
            ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 1), (-1, -1), 9),
            ('BACKGROUND', (0, 1), (-1, -1), colors.white),
            ('TEXTCOLOR', (0, 1), (-1, -1), colors.HexColor('#2d3748')),
            ('ALIGN', (0, 1), (0, -1), 'CENTER'),  # Centrer le numéro
            ('ALIGN', (5, 1), (5, -1), 'CENTER'),  # Centrer l'effectif
            ('LEFTPADDING', (0, 1), (-1, -1), 6),
            ('RIGHTPADDING', (0, 1), (-1, -1), 6),
            ('TOPPADDING', (0, 1), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            
            # Bordures professionnelles
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
            ('LINEBELOW', (0, 0), (-1, 0), 2, colors.HexColor('#1a365d')),
            
            # Alternance des couleurs de fond pour la lisibilité
            ('BACKGROUND', (0, 1), (-1, -1), colors.white),
        ]))
        
        # Ajouter l'alternance de couleurs pour les lignes
        for i in range(1, len(table_data)):
            if i % 2 == 0:  # Lignes paires
                filieres_table.setStyle(TableStyle([
                    ('BACKGROUND', (0, i), (-1, i), colors.HexColor('#f7fafc')),
                ]))
        
        story.append(filieres_table)
        
        
        
    else:
        # Message si aucune filière avec style approprié
        no_data_style = ParagraphStyle(
            'NoDataStyle',
            parent=styles['Normal'],
            fontSize=12,
            alignment=TA_CENTER,
            fontName='Helvetica-Oblique',
            textColor=colors.HexColor('#e53e3e'),
            borderWidth=1,
        )
        no_data_text = Paragraph("AUCUNE FILIÈRE À EXPORTER", no_data_style)
        story.append(no_data_text)
    
    
    
    # Construire le PDF
    doc.build(story)
    
    # Obtenir le PDF du buffer
    pdf = buffer.getvalue()
    buffer.close()
    
    # Retourner la réponse
    response.write(pdf)
    return response


# Vue Django pour utiliser la fonction d'exportation des filières


@require_http_methods(["GET"])
def exporter_filieres_pdf(request):
    """
    Vue Django pour générer le PDF des filières
    Version conforme aux standards de la Faculté des Sciences
    """
    try:
        return export_pdf_filieres(request)
    except Exception as e:
        # Log de l'erreur pour le débogage
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Erreur lors de la génération du PDF des filières: {str(e)}")
        
        return HttpResponse(
            f"Erreur lors de la génération du PDF: {str(e)}", 
            status=500,
            content_type='text/plain; charset=utf-8'
        )

#================================ visualiser les filieres =========================================================================
@login_required
@admin_required
def visualiser_materiel(request):
    search_query = ''
    materiel_list = Materiel.objects.all()

    if request.method == 'POST':
        if 'create' in request.POST:
            nom = request.POST.get('nom')
            reference = request.POST.get('reference')
            type_materiel = request.POST.get('type_materiel')
            etat = request.POST.get('etat')
            statut = request.POST.get('statut')
            quantite = request.POST.get('quantite')
            
            try:
                Materiel.objects.create(
                    nom=nom,
                    reference=reference,
                    type_materiel=type_materiel,
                    etat=etat,
                    statut=statut,
                    quantite=quantite
                )
                messages.success(request, 'Matériel ajouté avec succès !')
            except IntegrityError:
                messages.error(request, 'Un matériel avec cette référence existe déjà.')
            return redirect('theme:visualiser_materiel')

        elif 'update' in request.POST:
            materiel_id = request.POST.get('id')
            nom = request.POST.get('nom')
            reference = request.POST.get('reference')
            type_materiel = request.POST.get('type_materiel')
            etat = request.POST.get('etat')
            statut = request.POST.get('statut')
            quantite = request.POST.get('quantite')
            
            try:
                materiel = Materiel.objects.get(id=materiel_id)
                materiel.nom = nom
                materiel.reference = reference
                materiel.type_materiel = type_materiel
                materiel.etat = etat
                materiel.statut = statut
                materiel.quantite = quantite
                materiel.save()
                messages.success(request, 'Matériel mis à jour avec succès !')
            except Materiel.DoesNotExist:
                messages.error(request, 'Matériel non trouvé.')
            except IntegrityError:
                messages.error(request, 'Un matériel avec cette référence existe déjà.')
            return redirect('theme:visualiser_materiel')

        elif 'delete' in request.POST:
            materiel_id = request.POST.get('id')
            try:
                Materiel.objects.get(id=materiel_id).delete()
                messages.success(request, 'Matériel supprimé avec succès !')
            except Materiel.DoesNotExist:
                messages.error(request, 'Matériel non trouvé.')
            return redirect('theme:visualiser_materiel')

        elif 'search' in request.POST:
            search_query = request.POST.get('query', '')
            materiel_list = Materiel.objects.filter(
                Q(nom__icontains=search_query) |
                Q(reference__icontains=search_query) |
                Q(type_materiel__icontains=search_query) |
                Q(etat__icontains=search_query) |
                Q(statut__icontains=search_query)
            )

    # Statistics
    total_materiel = Materiel.objects.count()
    materiels_disponibles = Materiel.objects.filter(statut=Materiel.StatutMateriel.DISPONIBLE).count()
    materiels_maintenance = Materiel.objects.filter(etat=Materiel.EtatMateriel.REPARATION).count()
    total_salle = Salle.objects.count()
    total_campus = Campus.objects.count()

    context = {
        'materiels': materiel_list,
        'search_query': search_query,
        'total_materiel': total_materiel,
        'materiels_disponibles': materiels_disponibles,
        'materiels_maintenance': materiels_maintenance,
        'total_salle': total_salle,
        'total_campus': total_campus,
        'type_choices': Materiel.TypeMateriel.choices,
        'etat_choices': Materiel.EtatMateriel.choices,
        'status_choices': Materiel.StatutMateriel.choices,
    }
    return render(request, 'administrateur/materiels/visualiser_materiel.html', context)

@login_required
def export_pdf_materiels(request):
    """
    Fonction pour exporter la liste des matériels en PDF
    Conforme aux standards de la Faculté des Sciences de l'Université de Douala
    """
    # Récupérer tous les matériels
    materiels_list = Materiel.objects.all().order_by('nom')
    
    # Créer la réponse HTTP pour le PDF
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = 'attachment; filename="inventaire_materiels_faculte_sciences.pdf"'
    
    # Créer un buffer pour le PDF
    buffer = BytesIO()
    
    # Créer le document PDF en mode paysage pour accommoder plus de colonnes
    doc = SimpleDocTemplate(buffer, pagesize=landscape(A4), 
                          rightMargin=1.5*cm, leftMargin=1.5*cm, 
                          topMargin=2*cm, bottomMargin=2*cm)
    
    # Obtenir les styles par défaut
    styles = getSampleStyleSheet()
    
    # Créer des styles personnalisés conformes aux standards universitaires
    # En-tête institutionnel
    institution_style = ParagraphStyle(
        'InstitutionStyle',
        parent=styles['Normal'],
        fontSize=14,
        alignment=TA_CENTER,
        spaceAfter=6,
        fontName='Helvetica-Bold',
        textColor=colors.HexColor('#1a365d')  # Bleu institutionnel
    )
    
    # Sous-titre institutionnel
    sub_institution_style = ParagraphStyle(
        'SubInstitutionStyle',
        parent=styles['Normal'],
        fontSize=12,
        alignment=TA_CENTER,
        spaceAfter=20,
        fontName='Helvetica',
        textColor=colors.HexColor('#2d3748')
    )
    
    # Titre du document
    title_style = ParagraphStyle(
        'TitleStyle',
        parent=styles['Heading1'],
        fontSize=18,
        alignment=TA_CENTER,
        spaceAfter=30,
        spaceBefore=20,
        fontName='Helvetica-Bold',
        textColor=colors.HexColor('#1a365d')
    )
    
    # Style pour les informations de génération
    info_style = ParagraphStyle(
        'InfoStyle',
        parent=styles['Normal'],
        fontSize=10,
        alignment=TA_RIGHT,
        spaceAfter=20,
        fontName='Helvetica-Oblique',
        textColor=colors.HexColor('#4a5568')
    )
    
    # Style pour le pied de page
    footer_style = ParagraphStyle(
        'FooterStyle',
        parent=styles['Normal'],
        fontSize=9,
        alignment=TA_CENTER,
        spaceBefore=30,
        fontName='Helvetica',
        textColor=colors.HexColor('#718096')
    )
    
    # Contenu du document
    story = []
    
    # 1. Logo de l'université (placé en premier)
    try:
        logo_path = None
        possible_paths = [
            os.path.join(settings.BASE_DIR, 'public', 'static', 'img', 'logo.png'),
            os.path.join(settings.STATIC_ROOT, 'img', 'logo.png'),
            os.path.join(settings.BASE_DIR, 'static', 'img', 'logo.png'),
        ]
        
        if hasattr(settings, 'STATICFILES_DIRS'):
            for static_dir in settings.STATICFILES_DIRS:
                possible_paths.append(os.path.join(static_dir, 'img', 'logo.png'))
        
        for path in possible_paths:
            if os.path.exists(path):
                logo_path = path
                break
        
        if logo_path:
            logo = Image(logo_path, width=150, height=50)
            logo.hAlign = 'CENTER'
            logo.keepAspectRatio = True
            story.append(logo)
            story.append(Spacer(1, 0.5*cm))
        else:
            story.append(Paragraph("Logo non disponible", sub_institution_style))
            story.append(Spacer(1, 0.5*cm))
            
    except Exception as e:
        error_msg = Paragraph(f"Erreur logo: {str(e)}", info_style)
        story.append(error_msg)
        print(f"Erreur lors du traitement de l'image: {e}")

    # En-tête officiel de l'institution
    story.append(Paragraph("RÉPUBLIQUE DU CAMEROUN", institution_style))
    story.append(Paragraph("Paix - Travail - Patrie", sub_institution_style))
    story.append(Paragraph("UNIVERSITÉ DE DOUALA", institution_style))
    story.append(Paragraph("FACULTÉ DES SCIENCES", institution_style))
    story.append(Spacer(1, 0.5*cm))
    
    # Titre du document
    title = Paragraph("INVENTAIRE DES MATÉRIELS ET ÉQUIPEMENTS", title_style)
    story.append(title)
    
    # Informations de génération
    from datetime import datetime
    date_str = datetime.now().strftime("%d/%m/%Y à %H:%M")
    info_text = Paragraph(f"Document généré le {date_str}", info_style)
    story.append(info_text)
    story.append(Spacer(1, 0.8*cm))
    
    # Tableau des matériels avec style professionnel
    if materiels_list:
        # Préparer les données du tableau
        table_data = [['NOM DU MATÉRIEL', 'RÉFÉRENCE', 'TYPE', 'ÉTAT', 'STATUT', 'QUANTITÉ']]
        
        for index, materiel in enumerate(materiels_list, start=1):
            table_data.append([
                materiel.nom or 'Non spécifié',
                materiel.reference or 'Non spécifiée',
                materiel.type_materiel or 'Non spécifié',
                materiel.etat or 'Non spécifié',
                materiel.statut or 'Non spécifié',
                str(materiel.quantite) if materiel.quantite is not None else '0'
            ])
        
        # Créer le tableau avec largeurs optimisées pour le format paysage
        col_widths = [4*cm, 3*cm, 3*cm, 2.5*cm, 2.5*cm, 2*cm]
        materiels_table = Table(table_data, colWidths=col_widths)
        
        materiels_table.setStyle(TableStyle([
            # En-têtes - Style institutionnel
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a365d')),  # Bleu institutionnel
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 10),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('TOPPADDING', (0, 0), (-1, 0), 12),
            
            # Données - Style professionnel
            ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 1), (-1, -1), 9),
            ('BACKGROUND', (0, 1), (-1, -1), colors.white),
            ('TEXTCOLOR', (0, 1), (-1, -1), colors.HexColor('#2d3748')),
            ('ALIGN', (0, 1), (0, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            
            # Bordures professionnelles
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
            ('LINEBELOW', (0, 0), (-1, 0), 2, colors.HexColor('#1a365d')),
        ]))
        
        # Ajouter l'alternance de couleurs pour les lignes
        for i in range(1, len(table_data)):
            if i % 2 == 0:  # Lignes paires
                materiels_table.setStyle(TableStyle([
                    ('BACKGROUND', (0, i), (-1, i), colors.HexColor('#f7fafc')),
                ]))
        
        story.append(materiels_table)
        
        
        
    else:
        # Message si aucun matériel avec style approprié
        no_data_style = ParagraphStyle(
            'NoDataStyle',
            parent=styles['Normal'],
            fontSize=12,
            alignment=TA_CENTER,
            fontName='Helvetica-Oblique',
            textColor=colors.HexColor('#e53e3e'),
            borderWidth=1,
        )
        no_data_text = Paragraph("AUCUN MATÉRIEL À EXPORTER", no_data_style)
        story.append(no_data_text)
    
    
    
    # Construire le PDF
    doc.build(story)
    
    # Obtenir le PDF du buffer
    pdf = buffer.getvalue()
    buffer.close()
    
    # Retourner la réponse
    response.write(pdf)
    return response


# Vue Django pour utiliser la fonction d'exportation des matériels


@require_http_methods(["GET"])
def exporter_materiels_pdf(request):
    """
    Vue Django pour générer le PDF des matériels
    Version conforme aux standards de la Faculté des Sciences
    """
    try:
        return export_pdf_materiels(request)
    except Exception as e:
        # Log de l'erreur pour le débogage
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Erreur lors de la génération du PDF des matériels: {str(e)}")
        
        return HttpResponse(
            f"Erreur lors de la génération du PDF: {str(e)}", 
            status=500,
            content_type='text/plain; charset=utf-8'
        )

#====================================== visualiser les salles ================================================================

@login_required
def upload_salle(request):
    user = request.user
    if request.method == 'POST':
        fichier = request.FILES.get('file')
        if not fichier:
            messages.error(request, "Aucun fichier sélectionné.")
            return redirect("theme:visualiser_salles")  # Rediriger vers la vue des salles

        if not (fichier.name.endswith('.xls') or fichier.name.endswith('.xlsx')):
            messages.error(request, "Le fichier doit être au format Excel (.xls ou .xlsx).")
            return redirect("theme:visualiser_salle")

        nom_du_fichier = fichier.name
        nom_sans_ext = os.path.splitext(nom_du_fichier)[0].lower()

        # Section pour l'importation des salles
        if nom_sans_ext == 'salles':
            try:
                # Lire le fichier Excel
                df = pd.read_excel(fichier)
                
                # Vérifier que le fichier n'est pas vide
                if df.empty:
                    messages.error(request, "Le fichier Excel est vide.")
                    return redirect("theme:visualiser_salle")

                # Normaliser les noms de colonnes (minuscules, sans espaces, accents, etc.)
                df.columns = df.columns.astype(str).str.strip().str.lower()
                df.columns = df.columns.str.normalize('NFKD').str.encode('ascii', errors='ignore').str.decode('utf-8')
                
                # Dictionnaire de mapping des colonnes possibles
                colonnes_mapping = {
                    'nom': ['nom', 'name', 'salle', 'room', 'numero', 'numéro'],
                    'type_salle': ['type_salle', 'type', 'categorie', 'category', 'typologie'],
                    'description': ['description', 'desc', 'detail', 'details', 'caracteristiques'],
                    'capacite': ['capacite', 'capacity', 'places', 'nombre_places', 'effectif'],
                    'statut': ['statut', 'status', 'etat', 'état', 'disponibilite', 'disponibilité'],
                    'campus_id': ['campus_id', 'campus', 'id_campus', 'campus_nom', 'site']
                }
                
                # Trouver les colonnes correspondantes
                colonnes_correspondantes = {}
                colonnes_disponibles = list(df.columns)
                
                for colonne_standard, variations in colonnes_mapping.items():
                    colonne_trouvee = None
                    for variation in variations:
                        if variation in colonnes_disponibles:
                            colonne_trouvee = variation
                            break
                    
                    if colonne_trouvee:
                        colonnes_correspondantes[colonne_standard] = colonne_trouvee
                        colonnes_disponibles.remove(colonne_trouvee)
                    else:
                        # Si aucune correspondance exacte, chercher une correspondance partielle
                        for col in colonnes_disponibles:
                            for variation in variations:
                                if variation in col:
                                    colonnes_correspondantes[colonne_standard] = col
                                    colonnes_disponibles.remove(col)
                                    break
                            if colonne_standard in colonnes_correspondantes:
                                break
                
                # Vérifier que les colonnes obligatoires sont présentes
                if 'nom' not in colonnes_correspondantes:
                    messages.error(request, "Colonne 'nom' manquante. Les noms acceptés sont: " + ", ".join(colonnes_mapping['nom']))
                    return redirect("theme:visualiser_salle")

                # Renommer les colonnes pour utiliser les noms standardisés
                df_renamed = df.rename(columns={v: k for k, v in colonnes_correspondantes.items()})
                
                # Si les colonnes optionnelles ne sont pas trouvées, créer des colonnes vides
                for colonne in ['type_salle', 'description', 'capacite', 'statut', 'campus_id']:
                    if colonne not in df_renamed.columns:
                        df_renamed[colonne] = ''
                
                salles_importees = 0
                salles_existantes = 0
                erreurs = 0
                details_erreurs = []
                
                for idx, row in df_renamed.iterrows():
                    try:
                        # Récupérer les valeurs en fonction des colonnes standardisées
                        nom = str(row.get('nom', '')).strip()
                        
                        # Ignorer les lignes vides ou sans nom
                        if not nom or pd.isna(nom) or nom == 'nan':
                            continue
                        
                        type_salle = str(row.get('type_salle', '')).strip()
                        if pd.isna(type_salle) or type_salle == 'nan':
                            type_salle = 'Salle de cours'  # Valeur par défaut
                        
                        description = str(row.get('description', '')).strip()
                        if pd.isna(description) or description == 'nan':
                            description = ''
                        
                        # Gestion de la capacité (conversion en entier)
                        capacite = row.get('capacite', 0)
                        if pd.isna(capacite):
                            capacite = 0
                        else:
                            try:
                                capacite = int(float(capacite))
                            except (ValueError, TypeError):
                                capacite = 0
                        
                        statut = str(row.get('statut', '')).strip()
                        if pd.isna(statut) or statut == 'nan':
                            statut = 'Disponible'  # Valeur par défaut
                        
                        # Gestion du campus (recherche par ID ou nom)
                        campus_id_value = row.get('campus_id')
                        campus = None
                        
                        if not pd.isna(campus_id_value) and campus_id_value != '':
                            try:
                                # Essayer de trouver par ID
                                if str(campus_id_value).isdigit():
                                    campus = Campus.objects.get(id=int(campus_id_value))
                                else:
                                    # Essayer de trouver par nom
                                    campus = Campus.objects.get(nom__iexact=str(campus_id_value).strip())
                            except (Campus.DoesNotExist, ValueError):
                                details_erreurs.append(f"Ligne {idx+2}: Campus '{campus_id_value}' non trouvé")
                                continue
                        
                        # Créer ou mettre à jour la salle
                        defaults = {
                            'type_salle': type_salle,
                            'description': description,
                            'capacite': capacite,
                            'statut': statut
                        }
                        
                        if campus:
                            defaults['campus'] = campus
                        
                        obj, created = Salle.objects.update_or_create(
                            nom=nom,
                            defaults=defaults
                        )
                        
                        if created:
                            salles_importees += 1
                        else:
                            salles_existantes += 1
                            
                    except Exception as e:
                        erreurs += 1
                        details_erreurs.append(f"Ligne {idx+2}: {str(e)}")
                        print(f"Erreur ligne {idx+2}: {str(e)}")
                
                # Messages de résultat
                if salles_importees > 0:
                    messages.success(request, f"{salles_importees} salle(s) importée(s) avec succès.")
                if salles_existantes > 0:
                    messages.info(request, f"{salles_existantes} salle(s) existante(s) mise(s) à jour.")
                if erreurs > 0:
                    messages.warning(request, f"{erreurs} ligne(s) n'ont pas pu être importée(s).")
                    
                    # Pour le débogage, afficher quelques erreurs
                    if details_erreurs and len(details_erreurs) > 0:
                        erreurs_a_afficher = details_erreurs[:3]  # Afficher seulement les 3 premières erreurs
                        for err in erreurs_a_afficher:
                            messages.warning(request, err)
                        if len(details_erreurs) > 3:
                            messages.warning(request, f"... et {len(details_erreurs) - 3} autres erreurs.")

                return redirect("theme:visualiser_salle")

            except Exception as e:
                error_msg = f"Erreur lors de la lecture du fichier: {str(e)}"
                print(error_msg)
                messages.error(request, error_msg)
                return redirect("theme:visualiser_salle")
        else:
            messages.error(request, "Le fichier excel doit être nommé 'salles.xlsx' ou 'salles.xls'.")
            return redirect("theme:visualiser_salle")

    return redirect("theme:visualiser_salle")



@login_required
@admin_required
def visualiser_salle(request):
    search_query = ''
    if request.method == 'POST':
        if 'create' in request.POST:
            try:
                nom = request.POST.get('nom')
                capacite = request.POST.get('capacite')
                campus_id = request.POST.get('campus')
                statut = request.POST.get('statut')

                if nom and capacite and campus_id and statut:
                    # Vérifier si une salle avec le même nom existe déjà
                    if Salle.objects.filter(nom=nom).exists():
                        messages.error(request, 'Une salle avec ce nom existe déjà.')
                    else:
                        campus = Campus.objects.get(id=campus_id)
                        Salle.objects.create(
                            nom=nom,
                            capacite=int(capacite),
                            campus=campus,
                            statut=statut
                        )
                        messages.success(request, 'La salle a été ajoutée avec succès.')
                else:
                    messages.error(request, 'Veuillez remplir tous les champs obligatoires.')
            except Exception as e:
                messages.error(request, f"Une erreur est survenue lors de l'ajout de la salle: {e}")
            return redirect('theme:visualiser_salle')

        elif 'update' in request.POST:
            try:
                salle_id = request.POST.get('id')
                nom = request.POST.get('nom')
                salle_to_update = Salle.objects.get(id=salle_id)
                
                # Vérifier si une autre salle avec le même nom existe déjà (exclure la salle actuelle)
                if Salle.objects.filter(nom=nom).exclude(id=salle_id).exists():
                    messages.error(request, 'Une autre salle avec ce nom existe déjà.')
                else:
                    salle_to_update.nom = nom
                    salle_to_update.capacite = int(request.POST.get('capacite'))
                    salle_to_update.campus = Campus.objects.get(id=request.POST.get('campus'))
                    salle_to_update.statut = request.POST.get('statut')
                    salle_to_update.save()
                    messages.success(request, 'La salle a été modifiée avec succès.')
            except Exception as e:
                messages.error(request, f"Une erreur est survenue lors de la modification de la salle: {e}")
            return redirect('theme:visualiser_salle')

        elif 'delete' in request.POST:
            try:
                salle_id = request.POST.get('id')
                salle_to_delete = Salle.objects.get(id=salle_id)
                salle_to_delete.delete()
                messages.success(request, 'La salle a été supprimée avec succès.')
            except Exception as e:
                messages.error(request, f"Une erreur est survenue lors de la suppression de la salle: {e}")
            return redirect('theme:visualiser_salle')
        
        elif 'search' in request.POST:
            search_query = request.POST.get('query', '')
            salle_list = Salle.objects.select_related('campus').filter(
                Q(nom__icontains=search_query) |
                Q(capacite__icontains=search_query) |
                Q(campus__nom__icontains=search_query) |
                Q(statut__icontains=search_query)
            )
    else:
        salle_list = Salle.objects.select_related('campus').all()

    total_salle = Salle.objects.count()
    salle_disponibles = Salle.objects.filter(statut='Disponible').count()
    total_campus = Campus.objects.count()
    
    context = {
        'salle': salle_list,
        'total_campus': total_campus,
        'total_salle': total_salle,
        'salle_disponibles': salle_disponibles,
        'status_choices': Salle.StatutSalle.choices,
        'campus_choices': Campus.objects.all(),
        'search_query': search_query,
    }
    
    return render(request, 'administrateur/salles/visualiser_salle.html', context)
@admin_required
@login_required
def export_pdf_salles(request):
    """
    Fonction pour exporter la liste des salles en PDF
    Conforme aux standards de la Faculté des Sciences de l'Université de Douala
    """
    # Récupérer toutes les salles avec les champs spécifiques
    salles_list = Salle.objects.select_related('campus').all().order_by('nom')
    
    # Créer la réponse HTTP pour le PDF
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = 'attachment; filename="inventaire_salles_faculte_sciences.pdf"'
    
    # Créer un buffer pour le PDF
    buffer = BytesIO()
    
    # Créer le document PDF en mode paysage pour accommoder plus de colonnes
    doc = SimpleDocTemplate(buffer, pagesize=landscape(A4), 
                          rightMargin=1*cm, leftMargin=1*cm,  # Marges réduites
                          topMargin=1.5*cm, bottomMargin=1.5*cm)  # Marges réduites
    
    # Obtenir les styles par défaut
    styles = getSampleStyleSheet()
    
    # Créer des styles personnalisés conformes aux standards universitaires
    # En-tête institutionnel
    institution_style = ParagraphStyle(
        'InstitutionStyle',
        parent=styles['Normal'],
        fontSize=12,  # Taille réduite
        alignment=TA_CENTER,
        spaceAfter=4,
        fontName='Helvetica-Bold',
        textColor=colors.HexColor('#1a365d')
    )
    
    # Sous-titre institutionnel
    sub_institution_style = ParagraphStyle(
        'SubInstitutionStyle',
        parent=styles['Normal'],
        fontSize=10,  # Taille réduite
        alignment=TA_CENTER,
        spaceAfter=15,
        fontName='Helvetica',
        textColor=colors.HexColor('#2d3748')
    )
    
    # Titre du document
    title_style = ParagraphStyle(
        'TitleStyle',
        parent=styles['Heading1'],
        fontSize=16,  # Taille réduite
        alignment=TA_CENTER,
        spaceAfter=20,
        spaceBefore=15,
        fontName='Helvetica-Bold',
        textColor=colors.HexColor('#1a365d')
    )
    
    # Style pour les informations de génération
    info_style = ParagraphStyle(
        'InfoStyle',
        parent=styles['Normal'],
        fontSize=8,  # Taille réduite
        alignment=TA_RIGHT,
        spaceAfter=15,
        fontName='Helvetica-Oblique',
        textColor=colors.HexColor('#4a5568')
    )
    
    # Style pour le pied de page
    footer_style = ParagraphStyle(
        'FooterStyle',
        parent=styles['Normal'],
        fontSize=8,  # Taille réduite
        alignment=TA_CENTER,
        spaceBefore=20,
        fontName='Helvetica',
        textColor=colors.HexColor('#718096')
    )
    
    # Style pour les cellules d'en-tête
    header_style = ParagraphStyle(
        'HeaderStyle',
        parent=styles['Normal'],
        fontSize=9,  # Taille réduite
        alignment=TA_CENTER,
        fontName='Helvetica-Bold',
        textColor=colors.white,
        wordWrap=None
    )
    
    # Style pour les cellules de données
    cell_style = ParagraphStyle(
        'CellStyle',
        parent=styles['Normal'],
        fontSize=8,  # Taille réduite
        alignment=TA_LEFT,
        fontName='Helvetica',
        textColor=colors.HexColor('#2d3748')
    )
    
    # Style pour les cellules de données centrées
    cell_center_style = ParagraphStyle(
        'CellCenterStyle',
        parent=styles['Normal'],
        fontSize=8,  # Taille réduite
        alignment=TA_CENTER,
        fontName='Helvetica',
        textColor=colors.HexColor('#2d3748')
    )
    
    # Contenu du document
    story = []
    
    # 1. Logo de l'université (taille réduite)
    try:
        logo_path = None
        possible_paths = [
            os.path.join(settings.BASE_DIR, 'public', 'static', 'img', 'logo.png'),
            os.path.join(settings.STATIC_ROOT, 'img', 'logo.png'),
            os.path.join(settings.BASE_DIR, 'static', 'img', 'logo.png'),
        ]
        
        if hasattr(settings, 'STATICFILES_DIRS'):
            for static_dir in settings.STATICFILES_DIRS:
                possible_paths.append(os.path.join(static_dir, 'img', 'logo.png'))
        
        for path in possible_paths:
            if os.path.exists(path):
                logo_path = path
                break
        
        if logo_path:
            logo = Image(logo_path, width=120, height=40)  # Taille réduite
            logo.hAlign = 'CENTER'
            logo.keepAspectRatio = True
            story.append(logo)
            story.append(Spacer(1, 0.3*cm))  # Espacement réduit
        else:
            story.append(Spacer(1, 0.3*cm))
            
    except Exception as e:
        print(f"Erreur lors du traitement de l'image: {e}")

    # En-tête officiel de l'institution (texte compact)
    story.append(Paragraph("RÉPUBLIQUE DU CAMEROUN", institution_style))
    story.append(Paragraph("Paix - Travail - Patrie", sub_institution_style))
    story.append(Paragraph("UNIVERSITÉ DE DOUALA", institution_style))
    story.append(Paragraph("FACULTÉ DES SCIENCES", institution_style))
    story.append(Spacer(1, 0.3*cm))  # Espacement réduit
    
    # Titre du document
    title = Paragraph("INVENTAIRE DES SALLES ET ESPACES", title_style)
    story.append(title)
    
    # Informations de génération
    from datetime import datetime
    date_str = datetime.now().strftime("%d/%m/%Y à %H:%M")
    info_text = Paragraph(f"Document généré le {date_str}", info_style)
    story.append(info_text)
    story.append(Spacer(1, 0.5*cm))  # Espacement réduit
    
    # Tableau des salles avec style professionnel
    if salles_list:
        # Préparer les données du tableau avec seulement les champs demandés
        table_data = [[
            Paragraph('NOM DE LA SALLE', header_style),
            Paragraph('CAPACITÉ', header_style),
            Paragraph('CAMPUS', header_style),
            Paragraph('STATUT', header_style)
        ]]
        
        # Ajouter les données des salles (uniquement les champs demandés)
        for salle in salles_list:
            table_data.append([
                Paragraph(salle.nom, cell_style),
                Paragraph(str(salle.capacite), cell_center_style),
                Paragraph(salle.campus.nom if salle.campus else 'N/A', cell_style),
                Paragraph(salle.statut, cell_center_style)
            ])
        
        # Créer le tableau avec largeurs optimisées pour maximiser l'espace
        col_widths = [5*cm, 2*cm, 4*cm, 2.5*cm]  # Largeurs ajustées
        salles_table = Table(table_data, colWidths=col_widths, repeatRows=1)
        
        # Style du tableau avec espacement réduit
        salles_table.setStyle(TableStyle([
            # En-têtes - Style institutionnel
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a365d')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 9),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 8),  # Padding réduit
            ('TOPPADDING', (0, 0), (-1, 0), 8),     # Padding réduit
            ('VALIGN', (0, 0), (-1, 0), 'MIDDLE'),
            
            # Données - Style professionnel avec espacement réduit
            ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 1), (-1, -1), 8),
            ('BACKGROUND', (0, 1), (-1, -1), colors.white),
            ('TEXTCOLOR', (0, 1), (-1, -1), colors.HexColor('#2d3748')),
            ('ALIGN', (1, 1), (1, -1), 'CENTER'),
            ('ALIGN', (3, 1), (3, -1), 'CENTER'),
            ('VALIGN', (0, 1), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 1), (-1, -1), 3),   # Padding réduit
            ('RIGHTPADDING', (0, 1), (-1, -1), 3),  # Padding réduit
            ('TOPPADDING', (0, 1), (-1, -1), 4),    # Padding réduit
            ('BOTTOMPADDING', (0, 1), (-1, -1), 4), # Padding réduit
            
            # Bordures professionnelles
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
            ('LINEBELOW', (0, 0), (-1, 0), 2, colors.HexColor('#1a365d')),
        ]))
        
        # Ajouter l'alternance de couleurs pour les lignes paires
        for i in range(1, len(table_data)):
            if i % 2 == 0:
                salles_table.setStyle(TableStyle([
                    ('BACKGROUND', (0, i), (-1, i), colors.HexColor('#f7fafc')),
                ]))
        
        story.append(salles_table)
        
    else:
        # Message si aucune salle
        no_data_style = ParagraphStyle(
            'NoDataStyle',
            parent=styles['Normal'],
            fontSize=10,
            alignment=TA_CENTER,
            fontName='Helvetica-Oblique',
            textColor=colors.HexColor('#e53e3e')
        )
        no_data_text = Paragraph("AUCUNE SALLE À EXPORTER", no_data_style)
        story.append(no_data_text)
    
    # Pied de page compact
    story.append(Spacer(1, 1*cm))  # Espacement réduit
    footer_text = Paragraph("Division de la Programmation et du Suivi des Activités Académiques", footer_style)
    story.append(footer_text)
    
    # Construire le PDF
    doc.build(story)
    
    # Obtenir le PDF du buffer
    pdf = buffer.getvalue()
    buffer.close()
    
    # Retourner la réponse
    response.write(pdf)
    return response


# Vue Django pour utiliser la fonction d'exportation des salles
@require_http_methods(["GET"])
def exporter_salles_pdf(request):
    """
    Vue Django pour générer le PDF des salles
    Version conforme aux standards de la Faculté des Sciences
    """
    try:
        return export_pdf_salles(request)
    except Exception as e:
        # Log de l'erreur pour le débogage
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Erreur lors de la génération du PDF des salles: {str(e)}")
        
        return HttpResponse(
            f"Erreur lors de la génération du PDF: {str(e)}", 
            status=500,
            content_type='text/plain; charset=utf-8'
        )

# ================================================================================  visualiser etudiants  ======================================================================================

@login_required
@admin_required
def visualiser_etudiants(request):
    search_query = ''
    
    # Handle POST requests for deletion and search
    if request.method == 'POST':
        if 'delete' in request.POST:
            etudiant_id = request.POST.get('id')
            try:
                etudiant = User.objects.get(id=etudiant_id, role='etudiant')
                etudiant.delete()
                messages.success(request, 'Étudiant supprimé avec succès !')
            except User.DoesNotExist:
                messages.error(request, 'Étudiant non trouvé.')
            except Exception as e:
                messages.error(request, f"Une erreur est survenue : {e}")
            return redirect('theme:visualiser_etudiants')
        
        elif 'search' in request.POST:
            search_query = request.POST.get('query', '')
    
    # Fetch students based on search query or all
    etudiants_list = User.objects.filter(role='etudiant')
    if search_query:
        etudiants_list = etudiants_list.filter(
            Q(first_name__icontains=search_query) |
            Q(last_name__icontains=search_query) |
            Q(email__icontains=search_query) |
            Q(matricule__icontains=search_query) |
            Q(filiere__nom__icontains=search_query)
        )

    etudiants_list = etudiants_list.select_related('filiere').order_by('last_name', 'first_name')

    # Calculate statistics on the base queryset
    all_students_queryset = User.objects.filter(role='etudiant')
    total_etudiants = all_students_queryset.count()
    etudiants_masculins = all_students_queryset.filter(sexe='M').count()
    etudiants_feminins = all_students_queryset.filter(sexe='F').count()

    context = {
        'etudiants': etudiants_list,
        'total_etudiants': total_etudiants,
        'etudiants_masculins': etudiants_masculins,
        'etudiants_feminins': etudiants_feminins,
        'search_query': search_query,
    }
    
    
    return render(request, 'administrateur/etudiant/visualiser_etudiant.html', context)


@login_required
def export_pdf_etudiants(request):
    """
    Fonction pour exporter la liste des étudiants en PDF
    Conforme aux standards de la Faculté des Sciences de l'Université de Douala
    """
    try:
        # Récupérer tous les étudiants
        etudiants_list = User.objects.filter(role='etudiant').order_by('last_name', 'first_name')
        
        # Créer la réponse HTTP pour le PDF
        response = HttpResponse(content_type='application/pdf')
        response['Content-Disposition'] = 'attachment; filename="liste_etudiants_faculte_sciences.pdf"'
        
        # Créer un buffer pour le PDF
        buffer = BytesIO()
        
        # Créer le document PDF en mode paysage pour accommoder plus de colonnes
        doc = SimpleDocTemplate(buffer, pagesize=landscape(A4), 
                              rightMargin=1.5*cm, leftMargin=1.5*cm, 
                              topMargin=2*cm, bottomMargin=2*cm)
        
        # Obtenir les styles par défaut
        styles = getSampleStyleSheet()
        
        # Créer des styles personnalisés conformes aux standards universitaires
        # En-tête institutionnel
        institution_style = ParagraphStyle(
            'InstitutionStyle',
            parent=styles['Normal'],
            fontSize=14,
            alignment=TA_CENTER,
            spaceAfter=6,
            fontName='Helvetica-Bold',
            textColor=colors.HexColor('#1a365d')  # Bleu institutionnel
        )
        
        # Sous-titre institutionnel
        sub_institution_style = ParagraphStyle(
            'SubInstitutionStyle',
            parent=styles['Normal'],
            fontSize=12,
            alignment=TA_CENTER,
            spaceAfter=20,
            fontName='Helvetica',
            textColor=colors.HexColor('#2d3748')
        )
        
        # Titre du document
        title_style = ParagraphStyle(
            'TitleStyle',
            parent=styles['Heading1'],
            fontSize=18,
            alignment=TA_CENTER,
            spaceAfter=30,
            spaceBefore=20,
            fontName='Helvetica-Bold',
            textColor=colors.HexColor('#1a365d')
        )
        
        # Style pour les informations de génération
        info_style = ParagraphStyle(
            'InfoStyle',
            parent=styles['Normal'],
            fontSize=10,
            alignment=TA_RIGHT,
            spaceAfter=20,
            fontName='Helvetica-Oblique',
            textColor=colors.HexColor('#4a5568')
        )
        
        # Style pour les cellules d'en-tête
        header_style = ParagraphStyle(
            'HeaderStyle',
            parent=styles['Normal'],
            fontSize=10,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold',
            textColor=colors.white,
            wordWrap=None
        )
        
        # Style pour les cellules de données avec texte qui wrap
        cell_style = ParagraphStyle(
            'CellStyle',
            parent=styles['Normal'],
            fontSize=9,
            alignment=TA_LEFT,
            fontName='Helvetica',
            textColor=colors.HexColor('#2d3748'),
            wordWrap='CJK'  # Permet le retour à la ligne
        )
        
        # Style pour les cellules centrées
        cell_center_style = ParagraphStyle(
            'CellCenterStyle',
            parent=cell_style,
            alignment=TA_CENTER
        )
        
        # Contenu du document
        story = []
        
        # 1. Logo de l'université (placé en premier)
        try:
            logo_path = None
            possible_paths = [
                os.path.join(settings.BASE_DIR, 'public', 'static', 'img', 'logo.png'),
                os.path.join(settings.STATIC_ROOT, 'img', 'logo.png'),
                os.path.join(settings.BASE_DIR, 'static', 'img', 'logo.png'),
            ]
            
            if hasattr(settings, 'STATICFILES_DIRS'):
                for static_dir in settings.STATICFILES_DIRS:
                    possible_paths.append(os.path.join(static_dir, 'img', 'logo.png'))
            
            for path in possible_paths:
                if os.path.exists(path):
                    logo_path = path
                    break
            
            if logo_path:
                logo = Image(logo_path, width=150, height=50)
                logo.hAlign = 'CENTER'
                logo.keepAspectRatio = True
                story.append(logo)
                story.append(Spacer(1, 0.5*cm))
            else:
                story.append(Paragraph("Logo non disponible", sub_institution_style))
                story.append(Spacer(1, 0.5*cm))
                
        except Exception as e:
            error_msg = Paragraph(f"Erreur logo: {str(e)}", info_style)
            story.append(error_msg)
            print(f"Erreur lors du traitement de l'image: {e}")

        # 2. En-tête officiel de l'institution
        story.append(Paragraph("RÉPUBLIQUE DU CAMEROUN", institution_style))
        story.append(Paragraph("Paix - Travail - Patrie", sub_institution_style))
        story.append(Paragraph("UNIVERSITÉ DE DOUALA", institution_style))
        story.append(Paragraph("FACULTÉ DES SCIENCES", institution_style))
        story.append(Spacer(1, 0.5*cm))
        
        # 3. Titre du document
        title = Paragraph("LISTE DES ÉTUDIANTS", title_style)
        story.append(title)
        
        # 4. Informations de génération
        from datetime import datetime
        date_str = datetime.now().strftime("%d/%m/%Y à %H:%M")
        info_text = Paragraph(f"Document généré le {date_str}", info_style)
        story.append(info_text)
        story.append(Spacer(1, 0.8*cm))
        
        # 5. Tableau des étudiants avec style professionnel
        if etudiants_list:
            # Préparer les données du tableau
            table_data = [[
                Paragraph('MATRICULE', header_style),
                Paragraph('NOM', header_style),
                Paragraph('PRÉNOM', header_style),
                Paragraph('EMAIL', header_style),
                Paragraph('FILIÈRE', header_style),
                Paragraph('NIVEAU', header_style),
                Paragraph('SEXE', header_style)
            ]]
            
            for etudiant in etudiants_list:
                table_data.append([
                    Paragraph(etudiant.matricule or 'Non spécifié', cell_style),
                    Paragraph(etudiant.last_name or 'Non spécifié', cell_style),
                    Paragraph(etudiant.first_name or 'Non spécifié', cell_style),
                    Paragraph(etudiant.email or 'Non spécifié', cell_style),
                    Paragraph(etudiant.filiere.nom if etudiant.filiere else 'Non spécifié', cell_style),
                    Paragraph(str(etudiant.filiere.niveau) if etudiant.filiere and etudiant.filiere.niveau else 'Non spécifié', cell_center_style),
                    Paragraph(etudiant.get_sexe_display() if hasattr(etudiant, 'get_sexe_display') and etudiant.sexe else 'Non spécifié', cell_center_style)
                ])
            
            # Créer le tableau avec largeurs optimisées pour le format paysage
            col_widths = [3*cm, 3.5*cm, 3.5*cm, 4.5*cm, 4*cm, 2*cm, 2*cm]
            etudiants_table = Table(table_data, colWidths=col_widths, repeatRows=1)
            
            # Style du tableau conforme aux standards universitaires
            etudiants_table.setStyle(TableStyle([
                # En-têtes - Style institutionnel
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a365d')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('TOPPADDING', (0, 0), (-1, 0), 12),
                ('VALIGN', (0, 0), (-1, 0), 'MIDDLE'),
                
                # Données - Style professionnel
                ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
                ('FONTSIZE', (0, 1), (-1, -1), 9),
                ('BACKGROUND', (0, 1), (-1, -1), colors.white),
                ('TEXTCOLOR', (0, 1), (-1, -1), colors.HexColor('#2d3748')),
                ('ALIGN', (5, 1), (6, -1), 'CENTER'),  # Centrer le niveau et le sexe
                ('VALIGN', (0, 1), (-1, -1), 'TOP'),
                ('LEFTPADDING', (0, 1), (-1, -1), 4),
                ('RIGHTPADDING', (0, 1), (-1, -1), 4),
                ('TOPPADDING', (0, 1), (-1, -1), 6),
                ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
                
                # Bordures professionnelles
                ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
                ('LINEBELOW', (0, 0), (-1, 0), 2, colors.HexColor('#1a365d')),
                
                # Alternance des couleurs de fond pour la lisibilité
                ('BACKGROUND', (0, 1), (-1, -1), colors.white),
            ]))
            
            # Ajouter l'alternance de couleurs pour les lignes paires
            for i in range(1, len(table_data)):
                if i % 2 == 0:
                    etudiants_table.setStyle(TableStyle([
                        ('BACKGROUND', (0, i), (-1, i), colors.HexColor('#f7fafc')),
                    ]))
            
            story.append(etudiants_table)
            
            # Résumé avec style professionnel
            story.append(Spacer(1, 0.8*cm))
            
            # Calculer les statistiques
            total_etudiants = etudiants_list.count()
            
            # Compter par filière
            etudiants_par_filiere = {}
            for etudiant in etudiants_list:
                filiere_nom = etudiant.filiere.nom if etudiant.filiere else 'Non spécifié'
                etudiants_par_filiere[filiere_nom] = etudiants_par_filiere.get(filiere_nom, 0) + 1
            
            # Compter par sexe
            etudiants_par_sexe = {}
            for etudiant in etudiants_list:
                sexe = etudiant.get_sexe_display() if hasattr(etudiant, 'get_sexe_display') and etudiant.sexe else 'Non spécifié'
                etudiants_par_sexe[sexe] = etudiants_par_sexe.get(sexe, 0) + 1
            
            
            
        else:
            # Message si aucun étudiant
            no_data_style = ParagraphStyle(
                'NoDataStyle',
                parent=styles['Normal'],
                fontSize=12,
                alignment=TA_CENTER,
                fontName='Helvetica-Oblique',
                textColor=colors.HexColor('#e53e3e'),
                borderWidth=1,
            )
            no_data_text = Paragraph("AUCUN ÉTUDIANT À EXPORTER", no_data_style)
            story.append(no_data_text)
        
        # Construire le PDF
        doc.build(story)
        
        # Obtenir le PDF du buffer
        pdf = buffer.getvalue()
        buffer.close()
        
        # Retourner la réponse
        response.write(pdf)
        return response
        
    except Exception as e:
        # Log de l'erreur
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Erreur lors de la génération du PDF des étudiants: {str(e)}")
        
        return HttpResponse(
            f"Erreur lors de la génération du PDF: {str(e)}", 
            status=500,
            content_type='text/plain; charset=utf-8'
        )
    


# Vue Django pour utiliser la fonction d'exportation des étudiants


@require_http_methods(["GET"])
def exporter_etudiants_pdf(request):
    """
    Vue Django pour générer le PDF des étudiants
    Version conforme aux standards de la Faculté des Sciences
    """
    try:
        return export_pdf_etudiants(request)
    except Exception as e:
        # Log de l'erreur pour le débogage
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Erreur lors de la génération du PDF des étudiants: {str(e)}")
        
        return HttpResponse(
            f"Erreur lors de la génération du PDF: {str(e)}", 
            status=500,
            content_type='text/plain; charset=utf-8'
        )

#====================================================================visualiser enseignants ============================================================================================
@login_required
@admin_required
def visualiser_enseignants(request):
    search_query = ''
    
    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'add':
            try:
                email = request.POST.get('email')
                if not email:
                    messages.error(request, "L'email est obligatoire.")
                    return redirect('theme:visualiser_enseignants')
                
                if User.objects.filter(email=email).exists():
                    messages.error(request, f"Un utilisateur avec l'email {email} existe déjà.")
                    return redirect('theme:visualiser_enseignants')

                password = request.POST.get('password')
                
                User.objects.create_user(
                    email=email,
                    password=password,
                    first_name=request.POST.get('prenom', ''),
                    last_name=request.POST.get('nom', ''),
                    role='enseignant',
                    specialite=request.POST.get('specialite', ''),
                    sexe=request.POST.get('sexe', ''),
                    disponible=request.POST.get('disponibilite') == 'true'
                )
                messages.success(request, "L'enseignant a été ajouté avec succès.")
            except Exception as e:
                messages.error(request, f"Erreur lors de l'ajout de l'enseignant : {e}")
            return redirect('theme:visualiser_enseignants')

        elif action == 'edit':
            enseignant_id = request.POST.get('id')
            try:
                enseignant = User.objects.get(id=enseignant_id, role='enseignant')
                
                enseignant.last_name = request.POST.get('nom', '')
                enseignant.first_name = request.POST.get('prenom', '')
                enseignant.email = request.POST.get('email', '')
                enseignant.specialite = request.POST.get('specialite', '')
                enseignant.sexe = request.POST.get('sexe', '')
                enseignant.disponible = request.POST.get('disponibilite') == 'true'

                new_password = request.POST.get('password')
                if new_password:
                    enseignant.set_password(new_password)
                
                enseignant.save()
                messages.success(request, "L'enseignant a été mis à jour avec succès.")

            except User.DoesNotExist:
                messages.error(request, "Enseignant non trouvé.")
            except Exception as e:
                messages.error(request, f"Une erreur est survenue lors de la mise à jour : {e}")
            return redirect('theme:visualiser_enseignants')

        elif action == 'delete':
            enseignant_id = request.POST.get('id')
            try:
                User.objects.get(id=enseignant_id, role='enseignant').delete()
                messages.success(request, 'Enseignant supprimé avec succès !')
            except User.DoesNotExist:
                messages.error(request, 'Enseignant non trouvé.')
            return redirect('theme:visualiser_enseignants')

    # Search and GET request handling
    if request.method == 'POST' and 'search' in request.POST:
        search_query = request.POST.get('query', '')
    
    enseignants_list = User.objects.filter(role='enseignant')
    if search_query:
        enseignants_list = enseignants_list.filter(
            Q(first_name__icontains=search_query) |
            Q(last_name__icontains=search_query) |
            Q(email__icontains=search_query) |
            Q(specialite__icontains=search_query)
        )
    
    # Stats calculation
    total_enseignants = User.objects.filter(role='enseignant').count()
    enseignants_masculins = User.objects.filter(role='enseignant', sexe='M').count()
    enseignants_feminins = User.objects.filter(role='enseignant', sexe='F').count()
    enseignants_disponibles = User.objects.filter(role='enseignant', disponible=True).count()

    context = {
        'enseignants': enseignants_list.order_by('last_name', 'first_name'),
        'total_enseignants': total_enseignants,
        'enseignants_masculins': enseignants_masculins,
        'enseignants_feminins': enseignants_feminins,
        'enseignants_disponibles': enseignants_disponibles,
        'search_query': search_query,
    }
    return render(request, 'administrateur/enseignant/visualiser_enseignant.html', context)





@login_required
def upload_enseignant(request):
    user = request.user
    if request.method == 'POST':
        fichier = request.FILES.get('file')
        if not fichier:
            messages.error(request, "Aucun fichier sélectionné.")
            return redirect("theme:visualiser_enseignants")
        
        if not (fichier.name.endswith('.xls') or fichier.name.endswith('.xlsx')):
            messages.error(request, "Le fichier doit être au format Excel (.xls ou .xlsx).")
            return redirect("theme:visualiser_enseignants")
        
        nom_du_fichier = fichier.name
        nom_sans_ext = os.path.splitext(nom_du_fichier)[0].lower()

        # Section pour l'importation des enseignants
        if nom_sans_ext == 'enseignants':
            try:
                # Lire le fichier Excel
                df = pd.read_excel(fichier)
                
                # Vérifier que le fichier n'est pas vide
                if df.empty:
                    messages.error(request, "Le fichier Excel est vide.")
                    return redirect("theme:visualiser_enseignants")
                
                # Normaliser les noms de colonnes
                df.columns = df.columns.astype(str).str.strip().str.lower()
                df.columns = df.columns.str.normalize('NFKD').str.encode('ascii', errors='ignore').str.decode('utf-8')
                
                # Dictionnaire de mapping des colonnes possibles
                colonnes_mapping = {
                    'first_name': ['first_name', 'prenom', 'prenom', 'firstname', 'prenom'],
                    'last_name': ['last_name', 'nom', 'nom', 'lastname', 'nom'],
                    'email': ['email', 'mail', 'courriel', 'email'],
                    'specialite': ['specialite', 'specialite', 'speciality', 'domaine', 'matiere'],
                    'role': ['role', 'role', 'type', 'categorie'],
                    'password': ['password', 'mot_de_passe', 'mdp', 'pass', 'motdepasse'],  # Mot de passe obligatoire
                    'sexe': ['sexe', 'gender', 'genre'],
                    'disponible': ['disponible', 'disponibilite', 'available', 'availability']
                }
                
                # Trouver les colonnes correspondantes
                colonnes_correspondantes = {}
                colonnes_disponibles = list(df.columns)
                
                for colonne_standard, variations in colonnes_mapping.items():
                    colonne_trouvee = None
                    for variation in variations:
                        if variation in colonnes_disponibles:
                            colonne_trouvee = variation
                            break
                    
                    if colonne_trouvee:
                        colonnes_correspondantes[colonne_standard] = colonne_trouvee
                        colonnes_disponibles.remove(colonne_trouvee)
                
                # Vérifier que toutes les colonnes obligatoires sont présentes
                colonnes_obligatoires = ['first_name', 'last_name', 'email', 'password']  # password est maintenant obligatoire
                colonnes_manquantes = []
                
                for col in colonnes_obligatoires:
                    if col not in colonnes_correspondantes:
                        colonnes_manquantes.append(col)
                
                if colonnes_manquantes:
                    messages.error(request, f"Colonnes manquantes: {', '.join(colonnes_manquantes)}")
                    return redirect("theme:visualiser_enseignants")
                
                # Renommer les colonnes
                df_renamed = df.rename(columns={v: k for k, v in colonnes_correspondantes.items()})
                
                # Si les colonnes optionnelles ne sont pas trouvées, créer des colonnes vides
                for colonne in ['specialite', 'role', 'sexe', 'disponible']:
                    if colonne not in df_renamed.columns:
                        df_renamed[colonne] = ''
                
                enseignants_importes = 0
                enseignants_existants = 0
                erreurs = 0
                details_erreurs = []
                
                for idx, row in df_renamed.iterrows():
                    try:
                        # Récupérer les valeurs
                        first_name = str(row.get('first_name', '')).strip()
                        last_name = str(row.get('last_name', '')).strip()
                        email = str(row.get('email', '')).strip().lower()
                        password = str(row.get('password', '')).strip()
                        sexe = str(row.get('sexe', '')).strip().upper()
                        disponible_str = str(row.get('disponible', '')).strip().lower()
                        disponible = disponible_str == 'true' or disponible_str == 'oui' or disponible_str == 'yes' or disponible_str == '1'

                        # Valider le sexe
                        if sexe and sexe not in ['M', 'F']:
                            raise ValidationError("Le sexe doit être 'M' (Masculin) ou 'F' (Féminin).")
                        
                        # Vérifier que tous les champs obligatoires sont remplis
                        if not first_name or not last_name or not email or not password:
                            missing_fields = []
                            if not first_name: missing_fields.append('prénom')
                            if not last_name: missing_fields.append('nom')
                            if not email: missing_fields.append('email')
                            if not password: missing_fields.append('mot de passe')
                            raise ValidationError(f"Champs manquants: {', '.join(missing_fields)}")
                        
                        if pd.isna(first_name) or pd.isna(last_name) or pd.isna(email) or pd.isna(password):
                            raise ValidationError("Valeurs manquantes dans les champs obligatoires")
                        
                        # Valider le mot de passe selon les règles Django
                        try:
                            validate_password(password)
                        except ValidationError as e:
                            raise ValidationError(f"Mot de passe invalide: {', '.join(e.messages)}")
                        
                        specialite = str(row.get('specialite', '')).strip()
                        if pd.isna(specialite):
                            specialite = ''
                        
                        role = str(row.get('role', '')).strip() or 'enseignant'
                        if pd.isna(role):
                            role = 'enseignant'
                        
                        # Vérifier si l'utilisateur existe déjà
                        try:
                            user = User.objects.get(email=email)
                            # Mettre à jour l'utilisateur existant
                            user.first_name = first_name
                            user.last_name = last_name
                            user.role = role
                            user.specialite = specialite
                            user.sexe = sexe
                            user.disponible = disponible # Add disponible here
                            user.password = make_password(password)  # Mettre à jour le mot de passe
                            user.save()
                            enseignants_existants += 1
                            
                            messages.info(request, f"Enseignant {email} mis à jour avec nouveau mot de passe")
                            
                        except User.DoesNotExist:
                            # Créer un nouvel utilisateur
                            user = User.objects.create(
                                email=email,
                                first_name=first_name,
                                last_name=last_name,
                                role=role,
                                specialite=specialite,
                                sexe=sexe,
                                disponible=disponible, # Add disponible here
                                password=make_password(password)  # Hash du mot de passe
                            )
                            enseignants_importes += 1
                            
                            messages.success(request, 
                                f"Enseignant {email} créé avec succès - "
                                f"Mot de passe: {password}"
                            )
                            
                    except Exception as e:
                        erreurs += 1
                        error_msg = f"Ligne {idx+2}: {str(e)}"
                        details_erreurs.append(error_msg)
                        print(error_msg)
                
                # Messages de résultat récapitulatifs
                if enseignants_importes > 0:
                    messages.success(request, f"{enseignants_importes} enseignant(s) importé(s) avec succès.")
                
                if enseignants_existants > 0:
                    messages.info(request, f"{enseignants_existants} enseignant(s) existant(s) mis à jour.")
                
                if erreurs > 0:
                    messages.warning(request, f"{erreurs} ligne(s) n'ont pas pu être importée(s).")
                    if details_erreurs and len(details_erreurs) > 0:
                        for err in details_erreurs[:3]:  # Afficher seulement les 3 premières erreurs
                            messages.warning(request, err)
                        if len(details_erreurs) > 3:
                            messages.warning(request, f"... et {len(details_erreurs) - 3} autres erreurs.")
                
                return redirect("theme:visualiser_enseignants")
                
            except Exception as e:
                error_msg = f"Erreur lors de la lecture du fichier: {str(e)}"
                print(error_msg)
                messages.error(request, error_msg)
                return redirect("theme:visualiser_enseignants")
        else:
            messages.error(request, "Le fichier excel doit être nommé 'enseignants.xlsx' ou 'enseignants.xls'.")
            return redirect("theme:visualiser_enseignants")

    return redirect("theme:visualiser_enseignants")

@teacher_required
@login_required
def export_pdf_enseignants(request):
    """
    Fonction pour exporter la liste des enseignants en PDF
    Conforme aux standards de la Faculté des Sciences de l'Université de Douala
    """
    try:
        # Récupérer tous les enseignants
        enseignants_list = User.objects.filter(role='enseignant').order_by('last_name', 'first_name')
        
        # Créer la réponse HTTP pour le PDF
        response = HttpResponse(content_type='application/pdf')
        response['Content-Disposition'] = 'attachment; filename="liste_enseignants_faculte_sciences.pdf"'
        
        # Créer un buffer pour le PDF
        buffer = BytesIO()
        
        # Créer le document PDF en mode paysage pour accommoder plus de colonnes
        doc = SimpleDocTemplate(buffer, pagesize=landscape(A4), 
                            rightMargin=1.5*cm, leftMargin=1.5*cm, 
                            topMargin=2*cm, bottomMargin=2*cm)
        
        # Obtenir les styles par défaut
        styles = getSampleStyleSheet()
        
        # Créer des styles personnalisés conformes aux standards universitaires
        # En-tête institutionnel
        institution_style = ParagraphStyle(
            'InstitutionStyle',
            parent=styles['Normal'],
            fontSize=14,
            alignment=TA_CENTER,
            spaceAfter=6,
            fontName='Helvetica-Bold',
            textColor=colors.HexColor('#1a365d')  # Bleu institutionnel
        )
        
        # Sous-titre institutionnel
        sub_institution_style = ParagraphStyle(
            'SubInstitutionStyle',
            parent=styles['Normal'],
            fontSize=12,
            alignment=TA_CENTER,
            spaceAfter=20,
            fontName='Helvetica',
            textColor=colors.HexColor('#2d3748')
        )
        
        # Titre du document
        title_style = ParagraphStyle(
            'TitleStyle',
            parent=styles['Heading1'],
            fontSize=18,
            alignment=TA_CENTER,
            spaceAfter=30,
            spaceBefore=20,
            fontName='Helvetica-Bold',
            textColor=colors.HexColor('#1a365d')
        )
        
        # Style pour les informations de génération
        info_style = ParagraphStyle(
            'InfoStyle',
            parent=styles['Normal'],
            fontSize=10,
            alignment=TA_RIGHT,
            spaceAfter=20,
            fontName='Helvetica-Oblique',
            textColor=colors.HexColor('#4a5568')
        )
        
        # Style pour le pied de page
        footer_style = ParagraphStyle(
            'FooterStyle',
            parent=styles['Normal'],
            fontSize=9,
            alignment=TA_CENTER,
            spaceBefore=30,
            fontName='Helvetica',
            textColor=colors.HexColor('#718096')
        )
        
        # Style pour les cellules d'en-tête
        header_style = ParagraphStyle(
            'HeaderStyle',
            parent=styles['Normal'],
            fontSize=10,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold',
            textColor=colors.white,
            wordWrap=None
        )
        
        # Style pour les cellules de données avec texte qui wrap
        cell_style = ParagraphStyle(
            'CellStyle',
            parent=styles['Normal'],
            fontSize=9,
            alignment=TA_LEFT,
            fontName='Helvetica',
            textColor=colors.HexColor('#2d3748'),
            wordWrap='CJK'  # Permet le retour à la ligne
        )
        
        # Contenu du document
        story = []
        
        # 1. Logo de l'université (placé en premier)
        try:
            logo_path = None
            possible_paths = [
                os.path.join(settings.BASE_DIR, 'public', 'static', 'img', 'logo.png'),
                os.path.join(settings.STATIC_ROOT, 'img', 'logo.png'),
                os.path.join(settings.BASE_DIR, 'static', 'img', 'logo.png'),
            ]
            
            if hasattr(settings, 'STATICFILES_DIRS'):
                for static_dir in settings.STATICFILES_DIRS:
                    possible_paths.append(os.path.join(static_dir, 'img', 'logo.png'))
            
            for path in possible_paths:
                if os.path.exists(path):
                    logo_path = path
                    break
            
            if logo_path:
                logo = Image(logo_path, width=150, height=50)
                logo.hAlign = 'CENTER'
                logo.keepAspectRatio = True
                story.append(logo)
                story.append(Spacer(1, 0.5*cm))
            else:
                story.append(Paragraph("Logo non disponible", sub_institution_style))
                story.append(Spacer(1, 0.5*cm))
                
        except Exception as e:
            error_msg = Paragraph(f"Erreur logo: {str(e)}", info_style)
            story.append(error_msg)
            print(f"Erreur lors du traitement de l'image: {e}")

        # En-tête officiel de l'institution
        story.append(Paragraph("RÉPUBLIQUE DU CAMEROUN", institution_style))
        story.append(Paragraph("Paix - Travail - Patrie", sub_institution_style))
        story.append(Paragraph("UNIVERSITÉ DE DOUALA", institution_style))
        story.append(Paragraph("FACULTÉ DES SCIENCES", institution_style))
        story.append(Spacer(1, 0.5*cm))
        
        # Titre du document
        title = Paragraph("LISTE DES ENSEIGNANTS", title_style)
        story.append(title)
        
        # Informations de génération
        from datetime import datetime
        date_str = datetime.now().strftime("%d/%m/%Y à %H:%M")
        info_text = Paragraph(f"Document généré le {date_str}", info_style)
        story.append(info_text)
        story.append(Spacer(1, 0.8*cm))
        
        # Tableau des enseignants avec style professionnel
        if enseignants_list:
            # Préparer les données du tableau
            # En-têtes avec le style header_style (sans wordWrap)
            table_data = [[
                Paragraph('NOM', header_style),
                Paragraph('PRÉNOM', header_style),
                Paragraph('EMAIL', header_style),
                Paragraph('DISPONIBILITÉ', header_style),
                Paragraph('SPÉCIALITÉ', header_style),
                Paragraph('SEXE', header_style)
            ]]
            
            for enseignant in enseignants_list:
                table_data.append([
                    Paragraph(enseignant.last_name or 'Non spécifié', cell_style),
                    Paragraph(enseignant.first_name or 'Non spécifié', cell_style),
                    Paragraph(enseignant.email or 'Non spécifié', cell_style),
                    Paragraph('Disponible' if enseignant.disponible else 'Non disponible', cell_style),
                    Paragraph(enseignant.specialite or 'Non spécifié', cell_style),
                    Paragraph(enseignant.get_sexe_display() if hasattr(enseignant, 'get_sexe_display') else (enseignant.sexe or 'Non spécifié'), cell_style)
                ])
            
            # Créer le tableau avec largeurs optimisées pour le format paysage
            col_widths = [3.5*cm, 3.5*cm, 4.5*cm, 3*cm, 4*cm, 2*cm]
            enseignants_table = Table(table_data, colWidths=col_widths, repeatRows=1)
            
            # Style du tableau conforme aux standards universitaires
            enseignants_table.setStyle(TableStyle([
                # En-têtes - Style institutionnel
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a365d')),  # Bleu institutionnel
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('TOPPADDING', (0, 0), (-1, 0), 12),
                ('VALIGN', (0, 0), (-1, 0), 'MIDDLE'),
                
                # Données - Style professionnel
                ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
                ('FONTSIZE', (0, 1), (-1, -1), 9),
                ('BACKGROUND', (0, 1), (-1, -1), colors.white),
                ('TEXTCOLOR', (0, 1), (-1, -1), colors.HexColor('#2d3748')),
                ('ALIGN', (0, 1), (0, -1), 'CENTER'),
                ('VALIGN', (0, 1), (-1, -1), 'TOP'),
                ('LEFTPADDING', (0, 1), (-1, -1), 4),
                ('RIGHTPADDING', (0, 1), (-1, -1), 4),
                ('TOPPADDING', (0, 1), (-1, -1), 6),
                ('BOTTOMPadding', (0, 1), (-1, -1), 6),
                
                # Bordures professionnelles
                ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
                ('LINEBELOW', (0, 0), (-1, 0), 2, colors.HexColor('#1a365d')),
            ]))
            
            # Ajouter l'alternance de couleurs pour les lignes
            for i in range(1, len(table_data)):
                if i % 2 == 0:  # Lignes paires
                    enseignants_table.setStyle(TableStyle([
                        ('BACKGROUND', (0, i), (-1, i), colors.HexColor('#f7fafc')),
                    ]))
            
            story.append(enseignants_table)
            
            
            
        else:
            # Message si aucun enseignant avec style approprié
            no_data_style = ParagraphStyle(
                'NoDataStyle',
                parent=styles['Normal'],
                fontSize=12,
                alignment=TA_CENTER,
                fontName='Helvetica-Oblique',
                textColor=colors.HexColor('#e53e3e'),
                borderWidth=1,
                borderColor=colors.HexColor('#e53e3e'),
                borderPadding=15
            )
            no_data_text = Paragraph("AUCUN ENSEIGNANT À EXPORTER", no_data_style)
            story.append(no_data_text)
        
        
        
        # Construire le PDF
        doc.build(story)
        
        # Obtenir le PDF du buffer
        pdf = buffer.getvalue()
        buffer.close()
        
        # Retourner la réponse
        response.write(pdf)
        return response
        
    except Exception as e:
        # Log de l'erreur pour le débogage
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Erreur lors de la génération du PDF des enseignants: {str(e)}")
        
        return HttpResponse(
            f"Erreur lors de la génération du PDF: {str(e)}", 
            status=500,
            content_type='text/plain; charset=utf-8'
        )


# Vue Django pour utiliser la fonction d'exportation des enseignants
@require_http_methods(["GET"])
def exporter_enseignants_pdf(request):
    """
    Vue Django pour générer le PDF des enseignants
    Version conforme aux standards de la Faculté des Sciences
    """
    try:
        return export_pdf_enseignants(request)
    except Exception as e:
        # Log de l'erreur pour le débogage
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Erreur lors de la génération du PDF des enseignants: {str(e)}")
        
        return HttpResponse(
            f"Erreur lors de la génération du PDF: {str(e)}", 
            status=500,
            content_type='text/plain; charset=utf-8'
        )


#=================================================================================  visualiser unite d'enseignement ===============================================================================

@login_required
@admin_required
def visualiser_ue(request):
    search_query = ''
    ues_list = UniteEnseignement.objects.select_related('filiere').all()

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'add':
            try:
                code = request.POST.get('code')
                denomination = request.POST.get('denomination')
                credit = request.POST.get('credit')
                options = request.POST.get('options', '')
                filiere_id = request.POST.get('filiere')

                if code and denomination and credit and filiere_id:
                    filiere = Filiere.objects.get(id=filiere_id)
                    UniteEnseignement.objects.create(
                        code=code,
                        denomination=denomination,
                        nombre_credit=int(credit),
                        options=options,
                        filiere=filiere
                    )
                    messages.success(request, "L'UE a été ajoutée avec succès.")
                else:
                    messages.error(request, "Veuillez remplir tous les champs obligatoires.")
            except IntegrityError:
                messages.error(request, f"Une UE avec le code {code} existe déjà.")
            except Exception as e:
                messages.error(request, f"Une erreur est survenue : {e}")
            return redirect('theme:visualiser_ue')

        elif action == 'edit':
            ue_id = request.POST.get('id')
            try:
                ue = UniteEnseignement.objects.get(id=ue_id)
                ue.code = request.POST.get('code')
                ue.denomination = request.POST.get('denomination')
                ue.nombre_credit = int(request.POST.get('credit'))
                ue.options = request.POST.get('options', '')
                ue.filiere = Filiere.objects.get(id=request.POST.get('filiere'))
                ue.save()
                messages.success(request, "L'UE a été modifiée avec succès.")
            except UniteEnseignement.DoesNotExist:
                messages.error(request, "UE non trouvée.")
            except Exception as e:
                messages.error(request, f"Une erreur est survenue : {e}")
            return redirect('theme:visualiser_ue')

        elif action == 'delete':
            ue_id = request.POST.get('id')
            try:
                UniteEnseignement.objects.get(id=ue_id).delete()
                messages.success(request, "L'UE a été supprimée avec succès.")
            except UniteEnseignement.DoesNotExist:
                messages.error(request, "UE non trouvée.")
            return redirect('theme:visualiser_ue')

        elif action == 'search':
            search_query = request.POST.get('query', '')
            ues_list = ues_list.filter(
                Q(code__icontains=search_query) |
                Q(denomination__icontains=search_query) |
                Q(filiere__nom__icontains=search_query) |
                Q(options__icontains=search_query) |
                Q(updated_at__icontains=search_query)
            )

    total_ues = UniteEnseignement.objects.count()
    ues_sans_options = UniteEnseignement.objects.filter(Q(options__isnull=True) | Q(options='')).count()
    ues_avec_options = UniteEnseignement.objects.filter(options__isnull=False).exclude(options='').count()
    filieres = Filiere.objects.all()
    last_update = UniteEnseignement.objects.aggregate(Max('updated_at'))['updated_at__max']

    context = {
        'ues': ues_list,
        'filieres': filieres,
        'total_ues': total_ues,
        'ues_sans_options': ues_sans_options,
        'ues_avec_options': ues_avec_options,
        'search_query': search_query,
        'last_update': last_update,
    }
    return render(request, 'administrateur/ue/visualiser_ue.html', context)

@admin_required
@login_required
def upload_ue(request):
    user = request.user
    if request.method == 'POST':
        fichier = request.FILES.get('file')
        if not fichier:
            messages.error(request, "Aucun fichier sélectionné.")
            return redirect("theme:visualiser_ue")
        
        if not (fichier.name.endswith('.xls') or fichier.name.endswith('.xlsx')):
            messages.error(request, "Le fichier doit être au format Excel (.xls ou .xlsx).")
            return redirect("theme:visualiser_ue")
        
        nom_du_fichier = fichier.name
        nom_sans_ext = os.path.splitext(nom_du_fichier)[0].lower()

        # Section pour l'importation des UE
        if 'ue' in nom_sans_ext or 'unite' in nom_sans_ext or 'cours' in nom_sans_ext:
            try:
                # Lire le fichier Excel
                df = pd.read_excel(fichier)
                
                # Vérifier que le fichier n'est pas vide
                if df.empty:
                    messages.error(request, "Le fichier Excel est vide.")
                    return redirect("theme:visualiser_ue")
                
                # Normaliser les noms de colonnes
                df.columns = df.columns.astype(str).str.strip().str.lower()
                df.columns = df.columns.str.normalize('NFKD').str.encode('ascii', errors='ignore').str.decode('utf-8')
                
                # Dictionnaire de mapping des colonnes possibles
                colonnes_mapping = {
                    'code': ['code', 'codue', 'ue_code', 'code_ue', 'identifiant'],
                    'denomination': ['denomination', 'nom', 'titre', 'intitule', 'libelle', 'name'],
                    'nombre_credit': ['nombre_credit', 'credit', 'credits', 'ects', 'nb_credits'],
                    'options': ['options', 'option', 'choix', 'specialite', 'spec'],  # Ajout du mapping pour options
                    'filiere_id': ['filiere_id', 'filiere', 'id_filiere', 'filiere_code', 'code_filiere']
                }
                
                # Trouver les colonnes correspondantes
                colonnes_correspondantes = {}
                colonnes_disponibles = list(df.columns)
                
                for colonne_standard, variations in colonnes_mapping.items():
                    colonne_trouvee = None
                    for variation in variations:
                        if variation in colonnes_disponibles:
                            colonne_trouvee = variation
                            break
                    
                    if colonne_trouvee:
                        colonnes_correspondantes[colonne_standard] = colonne_trouvee
                        colonnes_disponibles.remove(colonne_trouvee)
                
                # Vérifier que les colonnes obligatoires sont présentes
                colonnes_obligatoires = ['code', 'denomination', 'nombre_credit', 'filiere_id']
                for col in colonnes_obligatoires:
                    if col not in colonnes_correspondantes:
                        messages.error(request, f"Colonne '{col}' manquante.")
                        return redirect("theme:visualiser_ue")
                
                # Renommer les colonnes
                df_renamed = df.rename(columns={v: k for k, v in colonnes_correspondantes.items()})
                
                # Si la colonne options n'est pas trouvée, créer une colonne vide
                if 'options' not in df_renamed.columns:
                    df_renamed['options'] = ''
                
                ues_importees = 0
                ues_existantes = 0
                ues_erreurs = 0
                details_erreurs = []
                
                for idx, row in df_renamed.iterrows():
                    try:
                        # Récupérer les valeurs
                        code = str(row.get('code', '')).strip()
                        denomination = str(row.get('denomination', '')).strip()
                        nombre_credit = row.get('nombre_credit', 0)
                        options = str(row.get('options', '')).strip()  # Récupération des options
                        filiere_id = row.get('filiere_id')
                        
                        # Ignorer les lignes vides
                        if not code or not denomination or pd.isna(nombre_credit) or pd.isna(filiere_id):
                            continue
                        
                        # Convertir le nombre de crédit en entier
                        try:
                            nombre_credit = int(nombre_credit)
                        except (ValueError, TypeError):
                            messages.error(request, f"Ligne {idx+2}: Le nombre de crédits doit être un nombre entier")
                            ues_erreurs += 1
                            continue
                        
                        # Vérifier que la filière existe
                        try:
                            if isinstance(filiere_id, str) and filiere_id.isdigit():
                                filiere_id = int(filiere_id)
                            
                            filiere = Filiere.objects.get(id=filiere_id)
                        except (ValueError, Filiere.DoesNotExist):
                            messages.error(request, f"Ligne {idx+2}: La filière avec ID {filiere_id} n'existe pas")
                            ues_erreurs += 1
                            continue
                        
                        # Vérifier si l'UE existe déjà
                        try:
                            ue = UniteEnseignement.objects.get(code=code)
                            # Mettre à jour l'UE existante
                            ue.denomination = denomination
                            ue.nombre_credit = nombre_credit
                            ue.options = options  # Mise à jour des options
                            ue.filiere = filiere
                            ue.save()
                            ues_existantes += 1
                            
                        except UniteEnseignement.DoesNotExist:
                            # Créer une nouvelle UE
                            UniteEnseignement.objects.create(
                                code=code,
                                denomination=denomination,
                                nombre_credit=nombre_credit,
                                options=options,  # Ajout des options
                                filiere=filiere
                            )
                            ues_importees += 1
                            
                    except Exception as e:
                        ues_erreurs += 1
                        details_erreurs.append(f"Ligne {idx+2}: {str(e)}")
                        print(f"Erreur ligne {idx+2}: {str(e)}")
                
                # Messages de résultat
                if ues_importees > 0:
                    messages.success(request, f"{ues_importees} UE(s) importée(s) avec succès.")
                
                if ues_existantes > 0:
                    messages.info(request, f"{ues_existantes} UE(s) existante(s) mise(s) à jour.")
                
                if ues_erreurs > 0:
                    messages.warning(request, f"{ues_erreurs} ligne(s) n'ont pas pu être importée(s).")
                    if details_erreurs and len(details_erreurs) > 0:
                        for err in details_erreurs[:3]:  # Afficher seulement les 3 premières erreurs
                            messages.warning(request, err)

                return redirect("theme:visualiser_ue")

            except Exception as e:
                error_msg = f"Erreur lors de la lecture du fichier: {str(e)}"
                print(error_msg)
                messages.error(request, error_msg)
                return redirect("theme:visualiser_ue")
        else:
            messages.error(request, "Le nom du fichier doit contenir 'ue', 'unite' ou 'cours'.")
            return redirect("theme:visualiser_ue")

    return redirect("theme:visualiser_ue")

@admin_required
@login_required
def export_pdf_ue(request):
    """
    Fonction pour exporter la liste des Unités d'Enseignement en PDF
    Conforme aux standards de la Faculté des Sciences de l'Université de Douala
    """
    try:
        # Récupérer tous les UE avec les relations nécessaires
        ue_list = UniteEnseignement.objects.select_related('filiere').order_by('code')
        
        # Créer la réponse HTTP pour le PDF
        response = HttpResponse(content_type='application/pdf')
        response['Content-Disposition'] = 'attachment; filename="liste_ue_faculte_sciences.pdf"'
        
        # Créer un buffer pour le PDF
        buffer = BytesIO()
        
        # Créer le document PDF en mode paysage pour accommoder plus de colonnes
        doc = SimpleDocTemplate(buffer, pagesize=landscape(A4), 
                            rightMargin=1.5*cm, leftMargin=1.5*cm, 
                            topMargin=2*cm, bottomMargin=2*cm)
        
        # Obtenir les styles par défaut
        styles = getSampleStyleSheet()
        
        # Créer des styles personnalisés conformes aux standards universitaires
        # En-tête institutionnel
        institution_style = ParagraphStyle(
            'InstitutionStyle',
            parent=styles['Normal'],
            fontSize=14,
            alignment=TA_CENTER,
            spaceAfter=6,
            fontName='Helvetica-Bold',
            textColor=colors.HexColor('#1a365d')  # Bleu institutionnel
        )
        
        # Sous-titre institutionnel
        sub_institution_style = ParagraphStyle(
            'SubInstitutionStyle',
            parent=styles['Normal'],
            fontSize=12,
            alignment=TA_CENTER,
            spaceAfter=20,
            fontName='Helvetica',
            textColor=colors.HexColor('#2d3748')
        )
        
        # Titre du document
        title_style = ParagraphStyle(
            'TitleStyle',
            parent=styles['Heading1'],
            fontSize=18,
            alignment=TA_CENTER,
            spaceAfter=30,
            spaceBefore=20,
            fontName='Helvetica-Bold',
            textColor=colors.HexColor('#1a365d'),
        )
        
        # Style pour les informations de génération
        info_style = ParagraphStyle(
            'InfoStyle',
            parent=styles['Normal'],
            fontSize=10,
            alignment=TA_RIGHT,
            spaceAfter=20,
            fontName='Helvetica-Oblique',
            textColor=colors.HexColor('#4a5568')
        )
        
        # Style pour les cellules d'en-tête
        header_style = ParagraphStyle(
            'HeaderStyle',
            parent=styles['Normal'],
            fontSize=10,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold',
            textColor=colors.white,
            wordWrap=None
        )
        
        # Style pour les cellules de données avec texte qui wrap
        cell_style = ParagraphStyle(
            'CellStyle',
            parent=styles['Normal'],
            fontSize=9,
            alignment=TA_LEFT,
            fontName='Helvetica',
            textColor=colors.HexColor('#2d3748'),
            wordWrap='CJK'  # Permet le retour à la ligne
        )
        
        # Style pour les cellules centrées
        cell_center_style = ParagraphStyle(
            'CellCenterStyle',
            parent=cell_style,
            alignment=TA_CENTER
        )
        
        # Style pour les cellules avec texte court
        cell_small_style = ParagraphStyle(
            'CellSmallStyle',
            parent=cell_style,
            fontSize=8,
            alignment=TA_CENTER
        )
        
        # Contenu du document
        story = []
        
        # 1. Logo de l'université (placé en premier)
        try:
            logo_path = None
            possible_paths = [
                os.path.join(settings.BASE_DIR, 'public', 'static', 'img', 'logo.png'),
                os.path.join(settings.STATIC_ROOT, 'img', 'logo.png'),
                os.path.join(settings.BASE_DIR, 'static', 'img', 'logo.png'),
            ]
            
            if hasattr(settings, 'STATICFILES_DIRS'):
                for static_dir in settings.STATICFILES_DIRS:
                    possible_paths.append(os.path.join(static_dir, 'img', 'logo.png'))
            
            for path in possible_paths:
                if os.path.exists(path):
                    logo_path = path
                    break
            
            if logo_path:
                logo = Image(logo_path, width=150, height=50)
                logo.hAlign = 'CENTER'
                logo.keepAspectRatio = True
                story.append(logo)
                story.append(Spacer(1, 0.5*cm))
            else:
                story.append(Paragraph("Logo non disponible", sub_institution_style))
                story.append(Spacer(1, 0.5*cm))
                
        except Exception as e:
            error_msg = Paragraph(f"Erreur logo: {str(e)}", info_style)
            story.append(error_msg)
            print(f"Erreur lors du traitement de l'image: {e}")

        # En-tête officiel de l'institution
        story.append(Paragraph("RÉPUBLIQUE DU CAMEROUN", institution_style))
        story.append(Paragraph("Paix - Travail - Patrie", sub_institution_style))
        story.append(Paragraph("UNIVERSITÉ DE DOUALA", institution_style))
        story.append(Paragraph("FACULTÉ DES SCIENCES", institution_style))
        story.append(Spacer(1, 0.5*cm))
        
        # Titre du document
        title = Paragraph("LISTE DES UNITÉS D'ENSEIGNEMENT", title_style)
        story.append(title)
        
        # Informations de génération
        from datetime import datetime
        date_str = datetime.now().strftime("%d/%m/%Y à %H:%M")
        info_text = Paragraph(f"Document généré le {date_str}", info_style)
        story.append(info_text)
        story.append(Spacer(1, 0.8*cm))
        
        # Tableau des UE avec style professionnel
        if ue_list:
            # Préparer les données du tableau
            table_data = [[
                Paragraph('CODE', header_style),
                Paragraph('DÉNOMINATION', header_style),
                Paragraph('CRÉDITS', header_style),
                Paragraph('OPTIONS', header_style),
                Paragraph('FILIÈRE', header_style),
                Paragraph('MISE À JOUR', header_style)
            ]]
            
            for ue in ue_list:
                # Formater les options (afficher "Aucune" si vide)
                options_display = ue.options if ue.options and ue.options.strip() else 'Aucune'
                
                # Formater la date de mise à jour
                updated_at_display = ue.updated_at.strftime("%d/%m/%Y") if ue.updated_at else 'N/A'
                
                table_data.append([
                    Paragraph(ue.code or 'Non spécifié', cell_center_style),
                    Paragraph(ue.denomination or 'Non spécifié', cell_style),
                    Paragraph(str(ue.nombre_credit) if ue.nombre_credit else '0', cell_center_style),
                    Paragraph(options_display, cell_small_style),
                    Paragraph(f"{ue.filiere.nom} | {ue.filiere.niveau}" if ue.filiere else 'Non spécifié', cell_style),
                    Paragraph(updated_at_display, cell_center_style)
                ])
            
            # Créer le tableau avec largeurs optimisées pour le format paysage
            col_widths = [2.5*cm, 6*cm, 2*cm, 3*cm, 4*cm, 2.5*cm]
            ue_table = Table(table_data, colWidths=col_widths, repeatRows=1)
            
            # Style du tableau conforme aux standards universitaires
            ue_table.setStyle(TableStyle([
                # En-têtes - Style institutionnel
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a365d')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('TOPPADDING', (0, 0), (-1, 0), 12),
                ('VALIGN', (0, 0), (-1, 0), 'MIDDLE'),
                
                # Données - Style professionnel
                ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
                ('FONTSIZE', (0, 1), (-1, -1), 9),
                ('BACKGROUND', (0, 1), (-1, -1), colors.white),
                ('TEXTCOLOR', (0, 1), (-1, -1), colors.HexColor('#2d3748')),
                ('ALIGN', (0, 1), (0, -1), 'CENTER'),
                ('ALIGN', (2, 1), (2, -1), 'CENTER'),
                ('ALIGN', (3, 1), (3, -1), 'CENTER'),
                ('ALIGN', (5, 1), (5, -1), 'CENTER'),
                ('VALIGN', (0, 1), (-1, -1), 'TOP'),
                ('LEFTPADDING', (0, 1), (-1, -1), 4),
                ('RIGHTPADDING', (0, 1), (-1, -1), 4),
                ('TOPPADDING', (0, 1), (-1, -1), 6),
                ('BOTTOMPadding', (0, 1), (-1, -1), 6),
                
                # Bordures professionnelles
                ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
                ('LINEBELOW', (0, 0), (-1, 0), 2, colors.HexColor('#1a365d')),
                
                # Alternance des couleurs de fond pour la lisibilité
                ('BACKGROUND', (0, 1), (-1, -1), colors.white),
            ]))
            
            # Ajouter l'alternance de couleurs pour les lignes paires
            for i in range(1, len(table_data)):
                if i % 2 == 0:
                    ue_table.setStyle(TableStyle([
                        ('BACKGROUND', (0, i), (-1, i), colors.HexColor('#f7fafc')),
                    ]))
            
            story.append(ue_table)
            
            # Résumé avec style professionnel
            story.append(Spacer(1, 0.8*cm))
            
            # Calculer les statistiques
            total_ue = ue_list.count()
            total_credits = sum(ue.nombre_credit for ue in ue_list if ue.nombre_credit)
            
            # Compter par options
            ue_avec_options = ue_list.filter(options__isnull=False).exclude(options='').count()
            ue_sans_options = total_ue - ue_avec_options
            
            # Compter par filière
            ue_par_filiere = {}
            for ue in ue_list:
                filiere = ue.filiere.nom if ue.filiere else 'Non spécifié'
                ue_par_filiere[filiere] = ue_par_filiere.get(filiere, 0) + 1
            
            # Cadre pour le résumé
            summary_style = ParagraphStyle(
                'SummaryStyle',
                parent=styles['Normal'],
                fontSize=11,
                alignment=TA_LEFT,
                fontName='Helvetica',
                textColor=colors.HexColor('#1a365d'),
                borderWidth=1,
                borderColor=colors.HexColor('#1a365d'),
                borderPadding=12,
                backColor=colors.HexColor('#f7fafc')
            )
            
            # Texte du résumé
            summary_text = f"""
            <b>RÉSUMÉ STATISTIQUE:</b><br/>
            • Total des Unités d'Enseignement: <b>{total_ue}</b><br/>
            • Total des crédits ECTS: <b>{total_credits}</b><br/>
            • UE avec options: <b>{ue_avec_options}</b><br/>
            • UE sans options: <b>{ue_sans_options}</b><br/>
            • Répartition par filière: {', '.join([f'{k} ({v})' for k, v in ue_par_filiere.items()])}
            """
            
            summary_paragraph = Paragraph(summary_text, summary_style)
            story.append(summary_paragraph)
            
        else:
            # Message si aucune UE
            no_data_style = ParagraphStyle(
                'NoDataStyle',
                parent=styles['Normal'],
                fontSize=12,
                alignment=TA_CENTER,
                fontName='Helvetica-Oblique',
                textColor=colors.HexColor('#e53e3e'),
                borderWidth=1,
            )
            no_data_text = Paragraph("AUCUNE UNITÉ D'ENSEIGNEMENT À EXPORTER", no_data_style)
            story.append(no_data_text)
        
        # Pied de page officiel
        story.append(Spacer(1, 1.5*cm))
        footer_style = ParagraphStyle(
            'FooterStyle',
            parent=styles['Normal'],
            fontSize=10,
            alignment=TA_CENTER,
            fontName='Helvetica-Oblique',
            textColor=colors.HexColor('#718096')
        )
        footer_text = Paragraph("Document officiel - Faculté des Sciences - Université de Douala", footer_style)
        story.append(footer_text)
        
        # Construire le PDF
        doc.build(story)
        
        # Obtenir le PDF du buffer
        pdf = buffer.getvalue()
        buffer.close()
        
        # Retourner la réponse
        response.write(pdf)
        return response
        
    except Exception as e:
        # Log de l'erreur
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Erreur lors de la génération du PDF des UE: {str(e)}")
        
        return HttpResponse(
            f"Erreur lors de la génération du PDF: {str(e)}", 
            status=500,
            content_type='text/plain; charset=utf-8'
        )

# Vue pour l'exportation PDF
@require_http_methods(["GET"])
def exporter_ue_pdf(request):
    """
    Vue Django pour générer le PDF des Unités d'Enseignement
    """
    try:
        return export_pdf_ue(request)
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Erreur lors de la génération du PDF des UE: {str(e)}")
        
        return HttpResponse(
            f"Erreur lors de la génération du PDF: {str(e)}", 
            status=500,
            content_type='text/plain; charset=utf-8'
        )

#+++++++++++   siualiser enseignements ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++


@admin_required
@login_required
def visualiser_enseignements(request):
    search_query = request.GET.get('query', '')
    filiere_filter_id = request.GET.get('filiere_filter', '')
    semestre_filter = request.GET.get('semestre_filter', '')

    # Base queryset avec tri par updated_at
    enseignements_list = Enseignement.objects.select_related(
        'ue', 'ue__filiere'
    ).prefetch_related(
        'enseignant_responsable'
    ).all().order_by('-updated_at')

    # Appliquer les filtres
    if search_query:
        enseignements_list = enseignements_list.filter(
            Q(ue__code__icontains=search_query) |
            Q(ue__denomination__icontains=search_query) |
            Q(semestre__icontains=search_query) |
            Q(enseignant_responsable__last_name__icontains=search_query) |
            Q(enseignant_responsable__first_name__icontains=search_query)
        ).distinct()

    if filiere_filter_id:
        enseignements_list = enseignements_list.filter(ue__filiere__id=filiere_filter_id)

    if semestre_filter:
        enseignements_list = enseignements_list.filter(semestre=semestre_filter)

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'add':
            try:
                ue_id = request.POST.get('ue')
                enseignant_ids = request.POST.getlist('enseignant_responsable')
                semestre = request.POST.get('semestre')
                volume_horaire = request.POST.get('volume_horaire')
                volume_horaire_planifie = request.POST.get('volume_horaire_planifie', 0)
                annee_academique = request.POST.get('annee_academique')

                if ue_id and semestre and annee_academique:
                    # Récupérer l'UE
                    ue = UniteEnseignement.objects.get(id=ue_id)
                    
                    # Création de l'enseignement
                    enseignement = Enseignement(
                        ue=ue,
                        semestre=semestre,
                        volume_horaire=int(volume_horaire) if volume_horaire else 0,
                        volume_horaire_planifie=float(volume_horaire_planifie) if volume_horaire_planifie else 0,
                        annee_academique=annee_academique,
                        nombre_etudiants=ue.get_nombre_etudiants_filiere()  # Nombre d'étudiants de la filière
                    )
                    
                    # Sauvegarde initiale
                    enseignement.save()
                    
                    # Ajout des relations ManyToMany avec les enseignants
                    if enseignant_ids:
                        enseignants = User.objects.filter(id__in=enseignant_ids, role='enseignant')
                        enseignement.enseignant_responsable.set(enseignants)
                    
                    messages.success(request, "L'enseignement a été ajouté avec succès.")
                    
                else:
                    messages.error(request, "Veuillez remplir tous les champs obligatoires.")
                    
            except UniteEnseignement.DoesNotExist:
                messages.error(request, "UE non trouvée.")
            except User.DoesNotExist:
                messages.error(request, "Enseignant non trouvé.")
            except ValidationError as e:
                messages.error(request, f"Erreur de validation: {e}")
            except Exception as e:
                messages.error(request, f"Une erreur est survenue: {str(e)}")
                
            return redirect('theme:visualiser_enseignement')

        elif action == 'edit':
            enseignement_id = request.POST.get('id')
            try:
                enseignement = Enseignement.objects.get(id=enseignement_id)
                ue_id = request.POST.get('ue')
                enseignant_ids = request.POST.getlist('enseignant_responsable')
                
                # Récupérer la nouvelle UE
                ue = UniteEnseignement.objects.get(id=ue_id)
                
                # Mise à jour des champs simples
                enseignement.ue = ue
                enseignement.semestre = request.POST.get('semestre')

                volume_horaire_str = request.POST.get('volume_horaire')
                enseignement.volume_horaire = int(volume_horaire_str) if volume_horaire_str else 0

                volume_horaire_planifie_str = request.POST.get('volume_horaire_planifie')
                enseignement.volume_horaire_planifie = float(volume_horaire_planifie_str.replace(',', '.')) if volume_horaire_planifie_str else 0

                enseignement.annee_academique = request.POST.get('annee_academique')
                enseignement.nombre_etudiants = ue.get_nombre_etudiants_filiere()  # Mise à jour du nombre d'étudiants
                
                # Mise à jour des relations ManyToMany avec les enseignants
                if enseignant_ids:
                    enseignants = User.objects.filter(id__in=enseignant_ids, role='enseignant')
                    enseignement.enseignant_responsable.set(enseignants)
                else:
                    enseignement.enseignant_responsable.clear()
                
                # Sauvegarde
                enseignement.save()
                messages.success(request, "L'enseignement a été modifié avec succès.")
                
            except Enseignement.DoesNotExist:
                messages.error(request, "Enseignement non trouvé.")
            except UniteEnseignement.DoesNotExist:
                messages.error(request, "UE non trouvée.")
            except ValidationError as e:
                messages.error(request, f"Erreur de validation: {e}")
            except Exception as e:
                messages.error(request, f"Une erreur est survenue: {str(e)}")
                
            return redirect('theme:visualiser_enseignement')

        elif action == 'delete':
            enseignement_id = request.POST.get('id')
            try:
                enseignement = Enseignement.objects.get(id=enseignement_id)
                enseignement.delete()
                messages.success(request, "L'enseignement a été supprimé avec succès.")
            except Enseignement.DoesNotExist:
                messages.error(request, "Enseignement non trouvé.")
            return redirect('theme:visualiser_enseignement')

    # Préparer les données pour le template
    ues = UniteEnseignement.objects.select_related('filiere').all()
    enseignants = User.objects.filter(role='enseignant')
    filieres = Filiere.objects.all()
    distinct_semestres = Enseignement.objects.values_list('semestre', flat=True).distinct().order_by('semestre')
    
    # Statistiques
    total_enseignements = Enseignement.objects.count()
    enseignements_par_semestre = Enseignement.objects.values('semestre').annotate(
        count=models.Count('id')
    ).order_by('semestre')
    
    # Volume horaire total
    volume_horaire_total = Enseignement.objects.aggregate(
        total=models.Sum('volume_horaire')
    )['total'] or 0

    # Dernière mise à jour
    last_update = Enseignement.objects.aggregate(
        last_update=models.Max('updated_at')
    )['last_update']

    # Préparer les données pour JavaScript
    enseignements_data_for_js = []
    for enseignement in enseignements_list:
        enseignements_data_for_js.append({
            'id': enseignement.id,
            'ue': {
                'id': enseignement.ue.id, 
                'code': enseignement.ue.code, 
                'denomination': enseignement.ue.denomination, 
                'filiere': enseignement.ue.filiere.nom if enseignement.ue.filiere else 'Non spécifié',
                'filiere_id': enseignement.ue.filiere.id if enseignement.ue.filiere else None,
                'niveau': enseignement.ue.filiere.niveau if enseignement.ue.filiere else 'Non spécifié',
                'nombre_etudiants': enseignement.ue.get_nombre_etudiants_filiere() if enseignement.ue.filiere else 0
            },
            'enseignants': [{
                'id': ens.id, 
                'full_name': ens.get_full_name(),
                'first_name': ens.first_name,
                'last_name': ens.last_name
            } for ens in enseignement.enseignant_responsable.all()],
            'semestre': enseignement.semestre,
            'volume_horaire': enseignement.volume_horaire or 0,
            'volume_horaire_planifie': enseignement.volume_horaire_planifie or 0,
            'nombre_etudiants': enseignement.nombre_etudiants or 0,
            'annee_academique': enseignement.annee_academique,
            'updated_at': enseignement.updated_at.isoformat() if enseignement.updated_at else None
        })

    context = {
        'enseignements': enseignements_list,
        'ues': ues,
        'enseignants': enseignants,
        'filieres': filieres,
        'distinct_semestres': distinct_semestres,
        'total_enseignements': total_enseignements,
        'enseignements_par_semestre': enseignements_par_semestre,
        'volume_horaire_total': volume_horaire_total,
        'last_update': last_update,
        'search_query': search_query,
        'filiere_filter_id': filiere_filter_id,
        'semestre_filter': semestre_filter,
        'enseignements_json': json.dumps(enseignements_data_for_js)
    }

    return render(request, 'administrateur/enseignement/visualiser_enseignement.html', context)

@login_required
@admin_required
def enseignant_details_api(request, enseignant_id):
    try:
        # Récupérer l'enseignant
        enseignant = User.objects.get(id=enseignant_id, role='enseignant')
        
        # Récupérer les enseignements
        enseignements_list = Enseignement.objects.select_related(
            'ue', 'ue__filiere'
        ).filter(enseignant_responsable=enseignant).order_by('-updated_at')
        
        # Préparer les données des enseignements
        enseignements_data = []
        for ens in enseignements_list:
            enseignements_data.append({
                'ue': ens.ue.code if ens.ue else None,
                'filiere': ens.ue.filiere.nom if ens.ue and ens.ue.filiere else None,
                'volume_horaire': ens.volume_horaire,
                'statut': 'Actif'  # Vous pouvez définir une logique pour le statut de l'enseignement si nécessaire
            })
        
        # Préparer la réponse
        data = {
            'id': enseignant.id,
            'fullname': enseignant.get_full_name(),
            'email': enseignant.email,
            'specialite': enseignant.specialite,
            'sexe': enseignant.get_sexe_display(),
            'disponibilite': 'Disponible' if enseignant.disponible else 'Non disponible',
            'date_creation': enseignant.created_at.strftime('%d/%m/%Y'),
            'date_modification': enseignant.updated_at.strftime('%d/%m/%Y'),
            'enseignements': enseignements_data
        }
        
        return JsonResponse(data)
        
    except User.DoesNotExist:
        return JsonResponse({'error': 'Enseignant non trouvé'}, status=404)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

@admin_required
@login_required
def get_info_ue(request):
    """API pour récupérer les informations d'une UE (type et nombre max d'étudiants)"""
    if request.method == 'GET' and request.GET.get('ue_id'):
        ue_id = request.GET.get('ue_id')
        try:
            ue = UniteEnseignement.objects.get(id=ue_id)
            max_etudiants = ue.get_nombre_etudiants_filiere()
            
            return JsonResponse({
                'success': True,
                'options': ue.options,
                'type_ue_display': ue.get_type_ue_display(),
                'max_etudiants': max_etudiants,
                'filiere': ue.filiere.nom
            })
        except UniteEnseignement.DoesNotExist:
            return JsonResponse({'success': False, 'error': 'UE non trouvée'})
    
    return JsonResponse({'success': False, 'error': 'Requête invalide'})



# import enseignemen
@admin_required
@login_required
def upload_enseignement(request):
    user = request.user
    if request.method == 'POST':
        fichier = request.FILES.get('file')
        if not fichier:
            messages.error(request, "Aucun fichier sélectionné.")
            return redirect("theme:visualiser_enseignement")
        
        if not (fichier.name.endswith('.xls') or fichier.name.endswith('.xlsx')):
            messages.error(request, "Le fichier doit être au format Excel (.xls ou .xlsx).")
            return redirect("theme:visualiser_enseignement")
        
        nom_du_fichier = fichier.name
        nom_sans_ext = os.path.splitext(nom_du_fichier)[0].lower()

        # Section pour l'importation des enseignements
        if 'enseignement' in nom_sans_ext or 'cours' in nom_sans_ext or 'planning' in nom_sans_ext:
            try:
                # Lire le fichier Excel
                df = pd.read_excel(fichier)
                
                # Vérifier que le fichier n'est pas vide
                if df.empty:
                    messages.error(request, "Le fichier Excel est vide.")
                    return redirect("theme:visualiser_enseignement")
                
                # Normaliser les noms de colonnes
                df.columns = df.columns.astype(str).str.strip().str.lower()
                df.columns = df.columns.str.normalize('NFKD').str.encode('ascii', errors='ignore').str.decode('utf-8')
                
                # Dictionnaire de mapping des colonnes possibles
                colonnes_mapping = {
                    'ue_id': ['ue_id', 'ue', 'id_ue', 'code_ue', 'ue_code', 'unite_enseignement'],
                    'enseignant_ids': ['enseignant_ids', 'enseignants', 'id_enseignants', 'professeurs_ids', 'enseignants_responsables'],
                    'semestre': ['semestre', 'session', 'periode', 'trimestre'],
                    'volume_horaire': ['volume_horaire', 'volume', 'heures', 'nb_heures', 'duree'],
                    'annee_academique': ['annee_academique', 'annee', 'academic_year', 'year'],
                    'nombre_etudiants': ['nombre_etudiants', 'etudiants', 'nb_etudiants', 'effectif', 'students'],
                }
                
                # Trouver les colonnes correspondantes
                colonnes_correspondantes = {}
                colonnes_disponibles = list(df.columns)
                
                for colonne_standard, variations in colonnes_mapping.items():
                    colonne_trouvee = None
                    for variation in variations:
                        if variation in colonnes_disponibles:
                            colonne_trouvee = variation
                            break
                    
                    if colonne_trouvee:
                        colonnes_correspondantes[colonne_standard] = colonne_trouvee
                        colonnes_disponibles.remove(colonne_trouvee)
                
                # Vérifier que les colonnes obligatoires sont présentes
                colonnes_obligatoires = ['ue_id', 'semestre', 'annee_academique']
                for col in colonnes_obligatoires:
                    if col not in colonnes_correspondantes:
                        messages.error(request, f"Colonne '{col}' manquante.")
                        return redirect("theme:visualiser_enseignement")
                
                # Renommer les colonnes
                df_renamed = df.rename(columns={v: k for k, v in colonnes_correspondantes.items()})
                
                # Si les colonnes optionnelles ne sont pas trouvées, créer des colonnes avec valeurs par défaut
                if 'volume_horaire' not in df_renamed.columns:
                    df_renamed['volume_horaire'] = 0
                
                if 'nombre_etudiants' not in df_renamed.columns:
                    df_renamed['nombre_etudiants'] = 0
                
                if 'enseignant_ids' not in df_renamed.columns:
                    df_renamed['enseignant_ids'] = None
                
                enseignements_importes = 0
                enseignements_existants = 0
                enseignements_erreurs = 0
                details_erreurs = []
                
                for idx, row in df_renamed.iterrows():
                    try:
                        # Récupérer les valeurs
                        ue_id_str = str(row.get('ue_id', '')).strip()
                        enseignant_ids_str = str(row.get('enseignant_ids', '')).strip() if not pd.isna(row.get('enseignant_ids')) else ''
                        semestre = str(row.get('semestre', '')).strip()
                        volume_horaire = row.get('volume_horaire', 0)
                        annee_academique = str(row.get('annee_academique', '')).strip()
                        nombre_etudiants = row.get('nombre_etudiants', 0)
                        
                        # Ignorer les lignes vides
                        if not ue_id_str or not semestre or not annee_academique:
                            continue
                        
                        # Convertir l'ID de l'UE
                        try:
                            ue_id = int(ue_id_str)
                        except ValueError:
                            messages.error(request, f"Ligne {idx+2}: Format d'ID UE invalide")
                            enseignements_erreurs += 1
                            continue
                        
                        # Convertir les IDs d'enseignants
                        enseignant_ids = []
                        if enseignant_ids_str:
                            try:
                                enseignant_ids = [int(eid.strip()) for eid in enseignant_ids_str.split(',') if eid.strip().isdigit()]
                            except ValueError:
                                messages.error(request, f"Ligne {idx+2}: Format d'IDs enseignant invalide")
                                enseignements_erreurs += 1
                                continue
                        
                        # Convertir les nombres
                        try:
                            volume_horaire = int(volume_horaire) if not pd.isna(volume_horaire) else 0
                            nombre_etudiants = int(nombre_etudiants) if not pd.isna(nombre_etudiants) else 0
                        except (ValueError, TypeError):
                            messages.error(request, f"Ligne {idx+2}: Les valeurs numériques doivent être des entiers")
                            enseignements_erreurs += 1
                            continue
                        
                        # Vérifier que l'UE existe
                        try:
                            ue = UniteEnseignement.objects.get(id=ue_id)
                        except UniteEnseignement.DoesNotExist:
                            messages.error(request, f"Ligne {idx+2}: L'UE avec ID {ue_id} n'existe pas")
                            enseignements_erreurs += 1
                            continue
                        
                        # Vérifier que les enseignants existent (si spécifiés)
                        enseignants = []
                        for enseignant_id in enseignant_ids:
                            try:
                                enseignant = User.objects.get(id=enseignant_id, role='enseignant')
                                enseignants.append(enseignant)
                            except User.DoesNotExist:
                                messages.error(request, f"Ligne {idx+2}: L'enseignant avec ID {enseignant_id} n'existe pas ou n'est pas un enseignant")
                                enseignements_erreurs += 1
                                continue
                        
                        # Vérifier si l'enseignement existe déjà (même UE, semestre et année)
                        try:
                            enseignement = Enseignement.objects.get(
                                ue=ue,
                                semestre=semestre,
                                annee_academique=annee_academique
                            )
                            # Mettre à jour l'enseignement existant
                            enseignement.volume_horaire = volume_horaire
                            enseignement.nombre_etudiants = nombre_etudiants
                            enseignement.save()
                            
                            # Mettre à jour les relations ManyToMany
                            enseignement.enseignant_responsable.set(enseignants)
                            
                            enseignements_existants += 1
                            
                        except Enseignement.DoesNotExist:
                            # Créer un nouvel enseignement
                            enseignement = Enseignement.objects.create(
                                ue=ue,
                                semestre=semestre,
                                volume_horaire=volume_horaire,
                                annee_academique=annee_academique,
                                nombre_etudiants=nombre_etudiants,
                            )
                            
                            # Ajouter les relations ManyToMany
                            enseignement.enseignant_responsable.set(enseignants)
                            
                            enseignements_importes += 1
                            
                    except Exception as e:
                        enseignements_erreurs += 1
                        details_erreurs.append(f"Ligne {idx+2}: {str(e)}")
                        print(f"Erreur ligne {idx+2}: {str(e)}")
                
                # Messages de résultat
                if enseignements_importes > 0:
                    messages.success(request, f"{enseignements_importes} enseignement(s) importé(s) avec succès.")
                
                if enseignements_existants > 0:
                    messages.info(request, f"{enseignements_existants} enseignement(s) existant(s) mis à jour.")
                
                if enseignements_erreurs > 0:
                    messages.warning(request, f"{enseignements_erreurs} ligne(s) n'ont pas pu être importée(s).")
                    if details_erreurs and len(details_erreurs) > 0:
                        for err in details_erreurs[:3]:
                            messages.warning(request, err)
                
                return redirect("theme:visualiser_enseignement")
                
            except Exception as e:
                error_msg = f"Erreur lors de la lecture du fichier: {str(e)}"
                print(error_msg)
                messages.error(request, error_msg)
                return redirect("theme:visualiser_enseignement")
        else:
            messages.error(request, "Le nom du fichier doit contenir 'enseignement', 'cours' ou 'planning'.")
            return redirect("theme:visualiser_enseignement")

    return redirect("theme:visualiser_enseignement")

# ============== exporter pdf ==============
@admin_required
@login_required
def export_pdf_enseignements(request):
    """
    Fonction pour exporter la liste des enseignements en PDF
    Conforme aux standards de la Faculté des Sciences de l'Université de Douala
    """
    try:
        # Récupérer tous les enseignements avec les relations nécessaires
        enseignements_list = Enseignement.objects.select_related(
            'ue', 'ue__filiere'
        ).prefetch_related(
            'enseignant_responsable'
        ).all().order_by('semestre')

        # Filtrer par semestre si le paramètre est présent dans la requête GET
        semestre = request.GET.get('semestre')
        if semestre:
            enseignements_list = enseignements_list.filter(semestre=semestre)
        
        # Créer la réponse HTTP pour le PDF
        response = HttpResponse(content_type='application/pdf')
        response['Content-Disposition'] = 'attachment; filename="liste_enseignements_faculte_sciences.pdf"'
        
        # Créer un buffer pour le PDF
        buffer = BytesIO()
        
        # Créer le document PDF en mode paysage pour accommoder plus de colonnes
        doc = SimpleDocTemplate(buffer, pagesize=landscape(A4), 
                              rightMargin=1.5*cm, leftMargin=1.5*cm, 
                              topMargin=2*cm, bottomMargin=2*cm)
        
        # Obtenir les styles par défaut
        styles = getSampleStyleSheet()
        
        # Créer des styles personnalisés conformes aux standards universitaires
        # En-tête institutionnel
        institution_style = ParagraphStyle(
            'InstitutionStyle',
            parent=styles['Normal'],
            fontSize=14,
            alignment=TA_CENTER,
            spaceAfter=6,
            fontName='Helvetica-Bold',
            textColor=colors.HexColor('#1a365d')  # Bleu institutionnel
        )
        
        # Sous-titre institutionnel
        sub_institution_style = ParagraphStyle(
            'SubInstitutionStyle',
            parent=styles['Normal'],
            fontSize=12,
            alignment=TA_CENTER,
            spaceAfter=20,
            fontName='Helvetica',
            textColor=colors.HexColor('#2d3748')
        )
        
        # Titre du document
        title_style = ParagraphStyle(
            'TitleStyle',
            parent=styles['Heading1'],
            fontSize=18,
            alignment=TA_CENTER,
            spaceAfter=30,
            spaceBefore=20,
            fontName='Helvetica-Bold',
            textColor=colors.HexColor('#1a365d')
        )
        
        # Style pour les informations de génération
        info_style = ParagraphStyle(
            'InfoStyle',
            parent=styles['Normal'],
            fontSize=10,
            alignment=TA_RIGHT,
            spaceAfter=20,
            fontName='Helvetica-Oblique',
            textColor=colors.HexColor('#4a5568')
        )
        
        # Style pour les cellules d'en-tête
        header_style = ParagraphStyle(
            'HeaderStyle',
            parent=styles['Normal'],
            fontSize=10,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold',
            textColor=colors.white,
            wordWrap=None
        )
        
        # Style pour les cellules de données avec texte qui wrap
        cell_style = ParagraphStyle(
            'CellStyle',
            parent=styles['Normal'],
            fontSize=9,
            alignment=TA_LEFT,
            fontName='Helvetica',
            textColor=colors.HexColor('#2d3748'),
            wordWrap='CJK'  # Permet le retour à la ligne
        )
        
        # Style pour les cellules centrées
        cell_center_style = ParagraphStyle(
            'CellCenterStyle',
            parent=cell_style,
            alignment=TA_CENTER
        )
        
        # Contenu du document - DÉFINIR story ICI
        story = []
        
        # 1. Logo de l'université (placé en premier)
        try:
            logo_path = None
            possible_paths = [
                os.path.join(settings.BASE_DIR, 'public', 'static', 'img', 'logo.png'),
                os.path.join(settings.STATIC_ROOT, 'img', 'logo.png'),
                os.path.join(settings.BASE_DIR, 'static', 'img', 'logo.png'),
            ]
            
            if hasattr(settings, 'STATICFILES_DIRS'):
                for static_dir in settings.STATICFILES_DIRS:
                    possible_paths.append(os.path.join(static_dir, 'img', 'logo.png'))
            
            for path in possible_paths:
                if os.path.exists(path):
                    logo_path = path
                    break
            
            if logo_path:
                logo = Image(logo_path, width=150, height=50)
                logo.hAlign = 'CENTER'
                logo.keepAspectRatio = True
                story.append(logo)
                story.append(Spacer(1, 0.5*cm))
            else:
                story.append(Paragraph("Logo non disponible", sub_institution_style))
                story.append(Spacer(1, 0.5*cm))
                
        except Exception as e:
            error_msg = Paragraph(f"Erreur logo: {str(e)}", info_style)
            story.append(error_msg)
            print(f"Erreur lors du traitement de l'image: {e}")

        # 2. En-tête officiel de l'institution
        story.append(Paragraph("RÉPUBLIQUE DU CAMEROUN", institution_style))
        story.append(Paragraph("Paix - Travail - Patrie", sub_institution_style))
        story.append(Paragraph("UNIVERSITÉ DE DOUALA", institution_style))
        story.append(Paragraph("FACULTÉ DES SCIENCES", institution_style))
        story.append(Spacer(1, 0.5*cm))
        
        # 3. Titre du document
        title_text = "LISTE DES ENSEIGNEMENTS"
        if semestre:
            title_text += f" - SEMESTRE {semestre}"
        title = Paragraph(title_text, title_style)
        story.append(title)
        
        # 4. Informations de génération
        from datetime import datetime
        date_str = datetime.now().strftime("%d/%m/%Y à %H:%M")
        info_text = Paragraph(f"Document généré le {date_str}", info_style)
        story.append(info_text)
        story.append(Spacer(1, 0.8*cm))
        
        # 5. Tableau des enseignements avec style professionnel
        if enseignements_list:
            # Préparer les données du tableau
            table_data = [[
                Paragraph('UE', header_style),
                Paragraph('ENSEIGNANT(s)', header_style),
                Paragraph('SEMESTRE', header_style),
                Paragraph('VOL. HORAIRE', header_style),
                Paragraph('ÉTUDIANTS', header_style),
                Paragraph('ANNÉE', header_style),
            ]]
            
            for enseignement in enseignements_list:
                # Récupérer les enseignants (ManyToMany)
                enseignants_info = []
                for enseignant in enseignement.enseignant_responsable.all():
                    enseignants_info.append(f"{enseignant.last_name} {enseignant.first_name}")
                
                enseignants_text = "<br/>".join(enseignants_info) if enseignants_info else 'Non spécifié'
                
                table_data.append([
                    Paragraph(enseignement.ue.code, cell_style),
                    Paragraph(enseignants_text, cell_style),
                    Paragraph(enseignement.semestre or 'Non spécifié', cell_center_style),
                    Paragraph(f"{enseignement.volume_horaire}h" if enseignement.volume_horaire else '0h', cell_center_style),
                    Paragraph(str(enseignement.nombre_etudiants) if enseignement.nombre_etudiants else '0', cell_center_style),
                    Paragraph(enseignement.annee_academique or 'Non spécifié', cell_center_style),
                ])
            
            # Créer le tableau avec largeurs optimisées pour le format paysage
            col_widths = [5*cm, 4*cm, 2.5*cm, 2.5*cm, 2*cm, 3*cm]
            enseignements_table = Table(table_data, colWidths=col_widths, repeatRows=1)
            
            # Style du tableau conforme aux standards universitaires
            enseignements_table.setStyle(TableStyle([
                # En-têtes - Style institutionnel
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a365d')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('TOPPADDING', (0, 0), (-1, 0), 12),
                ('VALIGN', (0, 0), (-1, 0), 'MIDDLE'),
                
                # Données - Style professionnel
                ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
                ('FONTSIZE', (0, 1), (-1, -1), 9),
                ('BACKGROUND', (0, 1), (-1, -1), colors.white),
                ('TEXTCOLOR', (0, 1), (-1, -1), colors.HexColor('#2d3748')),
                ('ALIGN', (2, 1), (4, -1), 'CENTER'),  # Semestre, Vol. Horaire, Étudiants
                ('ALIGN', (5, 1), (5, -1), 'CENTER'),  # Année
                ('VALIGN', (0, 1), (-1, -1), 'TOP'),
                ('LEFTPADDING', (0, 1), (-1, -1), 4),
                ('RIGHTPADDING', (0, 1), (-1, -1), 4),
                ('TOPPADDING', (0, 1), (-1, -1), 6),
                ('BOTTOMPADDING', (0, 1), (-1, -1), 6),
                
                # Bordures professionnelles
                ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
                ('LINEBELOW', (0, 0), (-1, 0), 2, colors.HexColor('#1a365d')),
                
                # Alternance des couleurs de fond pour la lisibilité
                ('BACKGROUND', (0, 1), (-1, -1), colors.white),
            ]))
            
            # Ajouter l'alternance de couleurs pour les lignes paires
            for i in range(1, len(table_data)):
                if i % 2 == 0:
                    enseignements_table.setStyle(TableStyle([
                        ('BACKGROUND', (0, i), (-1, i), colors.HexColor('#f7fafc')),
                    ]))
            
            story.append(enseignements_table)
            
            # Résumé avec style professionnel
            story.append(Spacer(1, 0.8*cm))
            
            # Calculer les statistiques
            total_enseignements = enseignements_list.count()
            total_volume_horaire = sum(enseignement.volume_horaire for enseignement in enseignements_list if enseignement.volume_horaire)
            total_etudiants = sum(enseignement.nombre_etudiants for enseignement in enseignements_list if enseignement.nombre_etudiants)
            
            # Compter par semestre
            enseignements_par_semestre = {}
            for enseignement in enseignements_list:
                semestre = enseignement.semestre or 'Non spécifié'
                enseignements_par_semestre[semestre] = enseignements_par_semestre.get(semestre, 0) + 1
            
            # Compter par année académique
            enseignements_par_annee = {}
            for enseignement in enseignements_list:
                annee = enseignement.annee_academique or 'Non spécifié'
                enseignements_par_annee[annee] = enseignements_par_annee.get(annee, 0) + 1
            
            # Cadre pour le résumé
            summary_style = ParagraphStyle(
                'SummaryStyle',
                parent=styles['Normal'],
                fontSize=11,
                alignment=TA_LEFT,
                fontName='Helvetica',
                textColor=colors.HexColor('#1a365d'),
                borderWidth=1,
                borderColor=colors.HexColor('#1a365d'),
                borderPadding=12,
                backColor=colors.HexColor('#f7fafc')
            )
            
            summary_text = f"""
            <b>RÉSUMÉ DU CATALOGUE DES ENSEIGNEMENTS</b><br/>
            • Total des enseignements: <b>{total_enseignements}</b><br/>
            • Total volume horaire: <b>{total_volume_horaire}h</b><br/>
            • Total d'étudiants: <b>{total_etudiants}</b><br/>
            • Répartition par semestre:<br/>
            """
            
            for semestre, count in enseignements_par_semestre.items():
                summary_text += f"   - {semestre}: {count} enseignement(s)<br/>"
            
            summary_text += "<br/>• Répartition par année académique:<br/>"
            for annee, count in enseignements_par_annee.items():
                summary_text += f"   - {annee}: {count} enseignement(s)<br/>"
            
            summary_paragraph = Paragraph(summary_text, summary_style)
            story.append(summary_paragraph)
            
        else:
            # Message si aucun enseignement
            no_data_style = ParagraphStyle(
                'NoDataStyle',
                parent=styles['Normal'],
                fontSize=12,
                alignment=TA_CENTER,
                fontName='Helvetica-Oblique',
                textColor=colors.HexColor('#e53e3e'),
                borderWidth=1,
            )
            no_data_text = Paragraph("AUCUN ENSEIGNEMENT À EXPORTER", no_data_style)
            story.append(no_data_text)
        
        # Construire le PDF
        doc.build(story)
        
        # Obtenir le PDF du buffer
        pdf = buffer.getvalue()
        buffer.close()
        
        # Retourner la réponse
        response.write(pdf)
        return response
        
    except Exception as e:
        # Log de l'erreur
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Erreur lors de la génération du PDF des enseignements: {str(e)}")
        
        return HttpResponse(
            f"Erreur lors de la génération du PDF: {str(e)}", 
            status=500,
            content_type='text/plain; charset=utf-8'
        )

@login_required
def export_enseignements_excel(request):
    """
    Fonction pour exporter la liste des enseignements en Excel
    """
    try:
        # Récupérer tous les enseignements avec les relations nécessaires
        enseignements_list = Enseignement.objects.select_related(
            'ue', 'ue__filiere'
        ).prefetch_related(
            'enseignant_responsable'
        ).all().order_by('semestre')

        # Filtrer par semestre si le paramètre est présent dans la requête GET
        semestre = request.GET.get('semestre')
        if semestre:
            enseignements_list = enseignements_list.filter(semestre=semestre)

        # Créer un DataFrame pandas
        data = []
        for enseignement in enseignements_list:
            enseignants = ", ".join([f"{e.first_name} {e.last_name}" for e in enseignement.enseignant_responsable.all()])
            data.append({
                'UE': enseignement.ue.code,
                'Enseignant(s)': enseignants,
                'Semestre': enseignement.semestre,
                'Volume Horaire': enseignement.volume_horaire,
                'Etudiants': enseignement.nombre_etudiants,
                'Année Académique': enseignement.annee_academique,
            })
        
        df = pd.DataFrame(data)

        # Créer la réponse HTTP pour le fichier Excel
        response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = 'attachment; filename="liste_enseignements.xlsx"'

        # Ecrire le DataFrame dans la réponse
        df.to_excel(response, index=False)

        return response

    except Exception as e:
        # Log de l'erreur
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Erreur lors de la génération du fichier Excel des enseignements: {str(e)}")
        
        return HttpResponse(
            f"Erreur lors de la génération du fichier Excel: {str(e)}", 
            status=500,
            content_type='text/plain; charset=utf-8'
        )

# Vue pour l'exportation PDF des enseignements
@require_http_methods(["GET"])
def exporter_enseignements_pdf(request):
    """
    Vue Django pour générer le PDF des Enseignements
    """
    try:
        return export_pdf_enseignements(request)
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Erreur lors de la génération du PDF des enseignements: {str(e)}")
        
        return HttpResponse(
            f"Erreur lors de la génération du PDF: {str(e)}", 
            status=500,
            content_type='text/plain; charset=utf-8'
        )
        






@admin_required
@login_required
def emplois_temps(request, cycle=None):
    """
    Afficher la liste des emplois du temps pour l'administrateur.
    """
    # Déterminer le cycle à afficher
    cycle_param = request.GET.get('cycle') or cycle or 'classique'  # Par défaut: classique
    
    # Stocker le cycle dans la session pour les redirections
    request.session['current_cycle'] = cycle_param
    
    filieres_qs = Filiere.objects.prefetch_related(
        Prefetch(
            'emplois',
            queryset=Emplois.objects.select_related(
                'salle', 
                'enseignement'
            ).prefetch_related(
                'enseignement__enseignant_responsable',
                'enseignement__ue'
            )
        )
    ).order_by('nom', 'niveau')
    
    # Filtrer par cycle si spécifié
    if cycle_param and cycle_param != 'tous':
        filieres = filieres_qs.filter(cycle=cycle_param)
    else:
        filieres = filieres_qs.all()
    
    # Récupérer tous les cycles disponibles pour le filtre
    cycles_disponibles = Filiere.objects.values_list('cycle', flat=True).distinct()

    for filiere in filieres:
        emplois_par_periode = defaultdict(lambda: {
            'horaires': set(),
            'grille': defaultdict(lambda: defaultdict(lambda: None))
        })

        for emploi in filiere.emplois.all():
            periode_key = f"Semestre {emploi.semestre} | {emploi.date_debut.strftime('%d/%m/%Y')} - {emploi.date_fin.strftime('%d/%m/%Y')}"
            
            # Formater l'horaire pour l'affichage avec les minutes
            horaire_formate = formater_horaire_affichage(emploi.horaire)
            
            emplois_par_periode[periode_key]['horaires'].add(horaire_formate)
            emplois_par_periode[periode_key]['grille'][horaire_formate][emploi.jour_index] = emploi

        filiere.emplois_par_periode = {}
        for periode, data in emplois_par_periode.items():
            # Trier les horaires par heure de début en utilisant une fonction de conversion
            def convertir_horaire_en_minutes(horaire_str):
                """Convertit un horaire string en minutes pour le tri"""
                try:
                    # Extraire l'heure de début
                    debut_str = horaire_str.split(' - ')[0].strip()
                    
                    # Gérer différents formats d'heure
                    if 'h' in debut_str:
                        if 'h30' in debut_str:
                            # Format avec demi-heure (ex: 10h30)
                            heures = int(debut_str.split('h')[0])
                            minutes = 30
                        else:
                            # Format standard (ex: 7h, 10h)
                            heures = int(debut_str.split('h')[0])
                            minutes = 0
                    else:
                        # Format numérique simple (ex: 7, 10, 13)
                        heures = int(debut_str)
                        minutes = 0
                    
                    return heures * 60 + minutes
                except (ValueError, IndexError):
                    return 0
            
            # Trier les horaires chronologiquement
            sorted_horaires = sorted(
                list(data['horaires']), 
                key=convertir_horaire_en_minutes
            )
            
            table_rows = []
            for horaire in sorted_horaires:
                row = {'horaire': horaire, 'jours': []}
                for jour_index in range(7):
                    emploi = data['grille'][horaire].get(jour_index)
                    row['jours'].append(emploi)
                table_rows.append(row)
            
            filiere.emplois_par_periode[periode] = {'table': table_rows}

        try:
            filiere.first_periode = list(filiere.emplois_par_periode.items())[0]
        except IndexError:
            filiere.first_periode = None

    # CORRECTION : Filtrer les dates disponibles par cycle
    if cycle_param and cycle_param != 'tous':
        # Récupérer les IDs des filières du cycle sélectionné
        filiere_ids = Filiere.objects.filter(cycle=cycle_param).values_list('id', flat=True)
        # Filtrer les emplois par ces filières
        dates_disponibles = Emplois.objects.filter(enseignement__ue__filiere_id__in=filiere_ids).values_list('date_debut', 'date_fin').distinct()
    else:
        dates_disponibles = Emplois.objects.values_list('date_debut', 'date_fin').distinct()
    
    periodes_disponibles = []
    
    for date_debut, date_fin in dates_disponibles:
        if date_debut and date_fin:
            periodes_disponibles.append({
                'debut': date_debut,
                'fin': date_fin,
                'label': f"{date_debut.strftime('%d/%m/%Y')} - {date_fin.strftime('%d/%m/%Y')}"
            })

    # CORRECTION : Compter les étudiants et emplois par cycle
    if cycle_param and cycle_param != 'tous':
        all_student_count = User.objects.filter(role="etudiant", filiere__cycle=cycle_param).count()
        # Utiliser la même approche pour compter les emplois
        filiere_ids = Filiere.objects.filter(cycle=cycle_param).values_list('id', flat=True)
        all_emplois_count = Emplois.objects.filter(enseignement__ue__filiere_id__in=filiere_ids).count()
    else:
        all_student_count = User.objects.filter(role="etudiant").count()
        all_emplois_count = Emplois.objects.count()

    context = {
        'user': request.user,
        'filieres': filieres,
        'all_student_count': all_student_count,
        'all_emplois_count': all_emplois_count,
        'jours': range(7),
        'jours_noms': ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"],
        'periodes_disponibles': periodes_disponibles,
        'cycles_disponibles': cycles_disponibles,
        'cycle_selected': cycle_param,
        'current_cycle': cycle_param,
    }
    
    return render(request, 'administrateur/emplois/emplois_temps.html', context)
    
@admin_required
@login_required
def show_add_emploi(request):
    """
    Afficher le formulaire d'ajout d'un emploi du temps avec gestion du cycle
    """
    filiere_id = request.GET.get('filiere_id')
    semestre = request.GET.get('semestre')
    cycle = request.GET.get('cycle', 'classique')  # Récupérer le cycle avec valeur par défaut
    
    if not filiere_id or not semestre:
        messages.error(request, 'Paramètres manquants : filière et semestre requis !')
        return redirect('emplois:emplois_temps')
    
    filiere = get_object_or_404(Filiere, id=filiere_id)
    
    # Vérifier que la filière correspond au cycle sélectionné
    if filiere.cycle != cycle:
        messages.error(request, f"La filière sélectionnée n'appartient pas au cycle {cycle}.")
        return redirect('theme:emplois_temps', cycle=cycle)
    
    # Stocker le cycle dans la session pour la redirection après ajout
    request.session['current_cycle'] = cycle
    
    # Récupérer les enseignements de ce semestre
    enseignements = Enseignement.objects.filter(
        semestre=semestre
    ).select_related('ue').prefetch_related('enseignant_responsable')
    
    # Filtrer pour garder seulement ceux liés à la filière
    enseignements_filtres = []
    for enseignement in enseignements:
        if enseignement.ue and enseignement.ue.filiere == filiere:
            enseignements_filtres.append(enseignement)
    
    salles = Salle.objects.filter(statut=Salle.StatutSalle.DISPONIBLE)
    
    horaires = [
        "08h00 - 10h00", 
        "10h00 - 12h00", 
        "12h00 - 14h00", 
        "14h00 - 16h00", 
        "16h00 - 18h00",
        "08h30 - 10h30",
        "10h30 - 12h30",
        "14h30 - 16h30"
    ]
    
    context = {
        'user': request.user,
        'filiere': filiere,
        'salles': salles,
        'enseignements': enseignements_filtres,
        'semestre': semestre,
        'cycle': cycle,  # Ajout du cycle dans le contexte
        'jours': ["0", "1", "2", "3", "4", "5", "6"],
        'horaires': horaires,
        'jours_noms': ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"],
    }
    
    return render(request, 'administrateur/emplois/ajouter.html', context)

@admin_required
@login_required
def delete_emploi_by_cell(request, emploi_id):
    """
    Supprimer une case de l'emploi du temps et mettre à jour le volume horaire
    avec redirection vers le bon cycle
    """

    
    try:
        emploi = Emplois.objects.get(id=emploi_id)
        
        # Récupérer le cycle de l'emploi pour la redirection
        cycle_redirection = 'classique'  # Valeur par défaut
        if emploi.enseignement and emploi.enseignement.ue and emploi.enseignement.ue.filiere:
            cycle_redirection = emploi.enseignement.ue.filiere.cycle
        
        # Calculer la durée du créneau avant suppression
        nouveau_debut, nouveau_fin = convertir_horaire_vers_heure(emploi.horaire)
        if nouveau_debut and nouveau_fin:
            duree_minutes = (nouveau_fin.hour * 60 + nouveau_fin.minute) - (nouveau_debut.hour * 60 + nouveau_debut.minute)
            duree_creneau = duree_minutes / 60.0
            
            # Mettre à jour le volume horaire planifié de l'enseignement
            enseignement = emploi.enseignement
            volume_actuel = enseignement.volume_horaire_planifie or 0
            nouveau_volume = max(0, volume_actuel - duree_creneau)
            enseignement.volume_horaire_planifie = nouveau_volume
            enseignement.save()
            
            # Supprimer l'emploi
            emploi.delete()
            
            messages.success(
                request,
                f"✅ Créneau supprimé. {duree_creneau:.1f}h restituées."
                f"Vous avez déjà planifié {enseignement.volume_horaire_planifie:.1f}h/{enseignement.volume_horaire:.1f}h. "
                f"Il vous reste {enseignement.volume_horaire - enseignement.volume_horaire_planifie:.1f}h pour ce cours "
                f"dispensé par {enseignement.get_enseignants_display() if enseignement.enseignant_responsable else 'non affecté'}",
                extra_tags=cycle_redirection
            )
        else:
            # Si on ne peut pas calculer la durée, supprimer sans mise à jour du volume
            emploi.delete()
            messages.success(
                request,
                "✅ Créneau supprimé avec succès.",
                extra_tags=cycle_redirection
            )

    except Emplois.DoesNotExist:
        messages.error(
            request,
            "❌ Erreur: Créneau introuvable.",
            extra_tags=cycle_redirection if 'cycle_redirection' in locals() else 'classique'
        )
    
    # Rediriger vers le bon cycle
    return redirect('theme:emplois_temps', cycle=cycle_redirection)

def formater_horaire_affichage(horaire_str):
    """
    Formate un horaire pour l'affichage avec les minutes
    Exemple: "10:30-12:00" -> "10h30 - 12h00"
    """
    try:
        if ':' in horaire_str and '-' in horaire_str:
            # Format "10:30-12:00"
            debut, fin = horaire_str.split('-')
            h_debut, m_debut = debut.split(':')
            h_fin, m_fin = fin.split(':')
            
            # Formater avec "h" au lieu de ":"
            debut_formate = f"{int(h_debut)}h{m_debut}" if m_debut != "00" else f"{int(h_debut)}h"
            fin_formate = f"{int(h_fin)}h{m_fin}" if m_fin != "00" else f"{int(h_fin)}h"
            
            return f"{debut_formate} - {fin_formate}"
        elif 'h' in horaire_str and '-' in horaire_str:
            # Format déjà correct "10h30-12h00"
            return horaire_str.replace('-', ' - ')
        else:
            # Format inconnu, retourner tel quel
            return horaire_str
    except:
        return horaire_str
    
def convertir_horaire_vers_heure(horaire_str):
    """
    Convertit un string d'horaire "08h30 - 12h45" en objets time
    Retourne (time_debut, time_fin)
    """
    try:
        # Nettoyer et parser le format "08h30 - 12h45"
        horaire_clean = horaire_str.replace(' ', '').replace('H', 'h').lower()
        
        # Séparer début et fin
        if '-' in horaire_clean:
            parties = horaire_clean.split('-')
            if len(parties) != 2:
                return None, None
            debut, fin = parties
        else:
            return None, None
        
        # Traitement de l'heure de début
        if 'h' in debut:
            h_debut, m_debut = debut.split('h')
            heure_debut = int(h_debut) if h_debut else 0
            minute_debut = int(m_debut) if m_debut else 0
        else:
            heure_debut = int(debut)
            minute_debut = 0
        
        # Traitement de l'heure de fin
        if 'h' in fin:
            h_fin, m_fin = fin.split('h')
            heure_fin = int(h_fin) if h_fin else 0
            minute_fin = int(m_fin) if m_fin else 0
        else:
            heure_fin = int(fin)
            minute_fin = 0
        
        # Valider les heures et minutes
        if not (0 <= heure_debut < 24 and 0 <= minute_debut < 60 and
                0 <= heure_fin < 24 and 0 <= minute_fin < 60):
            return None, None
            
        return time(heure_debut, minute_debut), time(heure_fin, minute_fin)
        
    except Exception as e:
        print(f"Erreur conversion horaire '{horaire_str}': {e}")
        return None, None



def horaires_chevauchent(horaire1_debut, horaire1_fin, horaire2_debut, horaire2_fin):
    """
    Vérifie si deux plages horaires se chevauchent (avec gestion des minutes)
    """
    # Convertir en minutes pour une comparaison précise
    debut1_min = horaire1_debut.hour * 60 + horaire1_debut.minute
    fin1_min = horaire1_fin.hour * 60 + horaire1_fin.minute
    debut2_min = horaire2_debut.hour * 60 + horaire2_debut.minute
    fin2_min = horaire2_fin.hour * 60 + horaire2_fin.minute
    
    return not (fin1_min <= debut2_min or debut1_min >= fin2_min)


@admin_required
@login_required
def store_emploi(request):
    """
    Enregistrer un nouvel emploi du temps avec gestion des volumes horaires
    + conflit capacité salle vs nombre d'étudiants
    """
    if request.method != 'POST':
        return redirect('theme:emplois_temps')
    
    # Récupérer le cycle depuis la session
    cycle = request.session.get('current_cycle', 'classique')
    
    # Vérifier si c'est une confirmation de dépassement de capacité
    force_creation = request.POST.get("force_creation") == "1"
    
    # Récupération des données
    date_debut = request.POST.get('date_debut')
    date_fin = request.POST.get('date_fin')
    semestre = request.POST.get('semestre')
    filiere_id = request.POST.get('filiere_id')
    salle_id = request.POST.get('salle_id')
    
    # Validation des champs
    if not all([date_debut, date_fin, semestre, filiere_id, salle_id]):
        messages.error(request, 'Tous les champs obligatoires doivent être remplis !')
        return redirect(f"{reverse('theme:show_add_emploi')}?filiere_id={filiere_id}&semestre={semestre}&cycle={cycle}")
    
    try:
        date_debut = datetime.strptime(date_debut, '%Y-%m-%d').date()
        date_fin = datetime.strptime(date_fin, '%Y-%m-%d').date()
    except ValueError:
        messages.error(request, 'Format de date invalide !')
        return redirect(f"{reverse('theme:show_add_emploi')}?filiere_id={filiere_id}&semestre={semestre}&cycle={cycle}")
    
    if date_debut > date_fin:
        messages.error(request, '⚠️ La date de début doit être antérieure à la date de fin !')
        return redirect(f"{reverse('theme:show_add_emploi')}?filiere_id={filiere_id}&semestre={semestre}&cycle={cycle}")
    
    try:
        filiere = get_object_or_404(Filiere, id=filiere_id)
        salle = get_object_or_404(Salle, id=salle_id)
    except:
        messages.error(request, 'Filière ou salle introuvable !')
        return redirect('theme:emplois_temps', cycle=cycle)
    
    # Récupérer les horaires
    horaires = request.POST.getlist('horaires[]')
    if not horaires:
        messages.error(request, 'Aucun horaire spécifié !')
        return redirect(f"{reverse('theme:show_add_emploi')}?filiere_id={filiere_id}&semestre={semestre}&cycle={cycle}")
    
    jours = ['Lundi', 'Mardi', 'Mercredi', 'Jeudi', 'Vendredi', 'Samedi', 'Dimanche']
    emplois_created = 0
    volumes_restants = {}
    
    # Pré-calcul volumes restants
    enseignements_ids = []
    for i, horaire in enumerate(horaires):
        for j in range(7):
            enseignement_id = request.POST.get(f'enseignement_id_{i}_{j}')
            if enseignement_id and enseignement_id not in enseignements_ids:
                enseignements_ids.append(enseignement_id)
    
    for enseignement_id in enseignements_ids:
        try:
            enseignement = Enseignement.objects.get(id=enseignement_id)
            volume_deja_planifie = enseignement.volume_horaire_planifie or 0
            volumes_restants[enseignement.id] = enseignement.volume_horaire - volume_deja_planifie
        except Enseignement.DoesNotExist:
            continue
    
    # Traitement des créneaux horaires
    for i, horaire in enumerate(horaires):
        if not horaire.strip():
            continue
        
        nouveau_debut, nouveau_fin = convertir_horaire_vers_heure(horaire)
        if not nouveau_debut or not nouveau_fin:
            messages.error(request, f'Format d\'horaire invalide : {horaire}')
            return redirect(f"{reverse('theme:show_add_emploi')}?filiere_id={filiere_id}&semestre={semestre}&cycle={cycle}")
            
        for j in range(7):
            enseignement_id = request.POST.get(f'enseignement_id_{i}_{j}')
            
            if enseignement_id:
                try:
                    enseignement = Enseignement.objects.get(id=enseignement_id)

                    # Vérification capacité salle vs nombre d'étudiants de ce cours
                    if not force_creation and enseignement.nombre_etudiants and enseignement.nombre_etudiants > salle.capacite:
                        request.session["salle_warning"] = {
                            "nb_etudiants": enseignement.nombre_etudiants,
                            "capacite": salle.capacite,
                            "filiere": filiere.nom,
                            "salle": salle.nom,
                            "enseignement": str(enseignement),
                            "date_debut": str(date_debut),
                            "date_fin": str(date_fin),
                            "semestre": semestre,
                            "filiere_id": filiere_id,
                            "salle_id": salle_id,
                            "horaire": horaire,
                            "jour_index": j,
                            "enseignement_id": enseignement.id,
                            "cycle": cycle  # Ajout du cycle dans la session warning
                        }
                        return redirect(f"{reverse('theme:show_add_emploi')}?filiere_id={filiere_id}&semestre={semestre}&cycle={cycle}")
                    
                    # Vérif volume horaire
                    duree_minutes = (nouveau_fin.hour * 60 + nouveau_fin.minute) - (nouveau_debut.hour * 60 + nouveau_debut.minute)
                    duree_creneau = duree_minutes / 60.0
                    
                    if enseignement.id not in volumes_restants:
                        volume_deja_planifie = enseignement.volume_horaire_planifie or 0
                        volumes_restants[enseignement.id] = enseignement.volume_horaire - volume_deja_planifie
                    
                    volume_restant = volumes_restants[enseignement.id]
                    
                    if volume_restant <= 0:
                        messages.error(request, f"⚠️ Volume horaire épuisé ! {enseignement} a déjà utilisé ses {enseignement.volume_horaire}h prévues")
                        return redirect(f"{reverse('theme:show_add_emploi')}?filiere_id={filiere_id}&semestre={semestre}&cycle={cycle}")
                    
                    if duree_creneau > volume_restant:
                        messages.error(request, f"⚠️ Créneau trop long ! {enseignement} n'a plus que {volume_restant:.1f}h restantes, impossible de planifier {duree_creneau:.1f}h")
                        return redirect(f"{reverse('theme:show_add_emploi')}?filiere_id={filiere_id}&semestre={semestre}&cycle={cycle}")
                    
                    # Vérif conflit salle
                    emplois_existants = Emplois.objects.filter(
                        jour_index=j,
                        salle=salle,
                        date_debut__lte=date_fin,
                        date_fin__gte=date_debut
                    )
                    
                    conflit_trouve = False
                    for emploi_existant in emplois_existants:
                        existant_debut, existant_fin = convertir_horaire_vers_heure(emploi_existant.horaire)
                        if existant_debut and existant_fin:
                            if horaires_chevauchent(nouveau_debut, nouveau_fin, existant_debut, existant_fin):
                                conflit_trouve = True
                                messages.error(request, f"⚠️ Conflit de salle ! La salle {salle.nom} est déjà occupée le {jours[j]} de {emploi_existant.horaire} par {emploi_existant.enseignement} (chevauchement avec {horaire})")
                                break
                    
                    if conflit_trouve:
                        return redirect(f"{reverse('theme:show_add_emploi')}?filiere_id={filiere_id}&semestre={semestre}&cycle={cycle}")
                    
                    # Vérif conflit enseignant
                    enseignants = enseignement.enseignant_responsable.all()
                    for enseignant in enseignants:
                        emplois_enseignant = Emplois.objects.filter(
                            jour_index=j,
                            date_debut__lte=date_fin,
                            date_fin__gte=date_debut,
                            enseignement__enseignant_responsable=enseignant
                        )
                        
                        for emploi_enseignant in emplois_enseignant:
                            enseignant_debut, enseignant_fin = convertir_horaire_vers_heure(emploi_enseignant.horaire)
                            if enseignant_debut and enseignant_fin:
                                if horaires_chevauchent(nouveau_debut, nouveau_fin, enseignant_debut, enseignant_fin):
                                    messages.error(request, f"⚠️ Conflit d'enseignant ! {enseignant.get_full_name()} a déjà un cours le {jours[j]} de {emploi_enseignant.horaire} ({emploi_enseignant.enseignement}) dans la salle {emploi_enseignant.salle.nom} (chevauchement avec {horaire} pour {enseignement} dans la salle {salle.nom})")
                                    return redirect(f"{reverse('theme:show_add_emploi')}?filiere_id={filiere_id}&semestre={semestre}&cycle={cycle}")
                    
                    # Vérification CONFLIT ENSEIGNEMENT COMMUN (même UE, peu importe la salle)
                    ue = enseignement.ue
                    if ue:
                        filieres_enseignement = {ue.filiere}  # Un seul élément dans un set
                        est_enseignement_commun = False  # Une seule UE = pas commun
                        
                        # Vérifier les conflits pour cette UE spécifique
                        emplois_communs = Emplois.objects.filter(
                            jour_index=j,
                            date_debut__lte=date_fin,
                            date_fin__gte=date_debut,
                            enseignement__ue=ue  # Filtrer par la même UE
                        )
                        
                        for emploi_commun in emplois_communs:
                            commun_debut, commun_fin = convertir_horaire_vers_heure(emploi_commun.horaire)
                            if commun_debut and commun_fin:
                                if horaires_chevauchent(nouveau_debut, nouveau_fin, commun_debut, commun_fin):
                                    messages.error(request, f"⚠️ Cet enseignement ({ue.code}) est déjà programmé le {jours[j]} de {emploi_commun.horaire} dans la salle {emploi_commun.salle.nom} (chevauchement avec {horaire} dans la salle {salle.nom})")
                                    return redirect(f"{reverse('theme:show_add_emploi')}?filiere_id={filiere_id}&semestre={semestre}&cycle={cycle}")
                    else:
                        filieres_enseignement = set()
                        est_enseignement_commun = False

                    # CRÉATION DE L'EMPLOI DU TEMPS
                    if ue and filiere == ue.filiere:  # Vérifier que la filière correspond
                        Emplois.objects.create(
                            enseignement=enseignement,
                            horaire=horaire,
                            date=date_debut,
                            jour_index=j,
                            filiere=filiere,
                            salle=salle,
                            date_debut=date_debut,
                            date_fin=date_fin,
                            semestre=semestre
                        )
                        emplois_created += 1
                    
                    # MISE À JOUR DIRECTE DANS LA BASE DE DONNÉES
                    volume_actuel_planifie = enseignement.volume_horaire_planifie or 0
                    nouveau_volume_planifie = volume_actuel_planifie + duree_creneau
                    enseignement.volume_horaire_planifie = nouveau_volume_planifie
                    enseignement.save()
                    
                    # Mise à jour du volume horaire restant en mémoire
                    volumes_restants[enseignement.id] -= duree_creneau
                    
                    # Message d'information sur le volume restant
                    if volumes_restants[enseignement.id] > 0:
                        messages.info(request, f"📋 {enseignement} : {duree_creneau:.1f}h planifiées. Il reste {volumes_restants[enseignement.id]:.1f}h à planifier pour {', '.join(str(ens) for ens in enseignement.enseignant_responsable.all())}")
                    else:
                        messages.success(request, f"✅ {enseignement} : Volume horaire complet ! Toutes les {enseignement.volume_horaire}h ont été planifiées")
                    
                except Enseignement.DoesNotExist:
                    messages.error(request, f'Enseignement avec ID {enseignement_id} introuvable !')
                    return redirect(f"{reverse('theme:show_add_emploi')}?filiere_id={filiere_id}&semestre={semestre}&cycle={cycle}")
                except Exception as e:
                    messages.error(request, f'Erreur lors de la création : {str(e)}')
                    return redirect(f"{reverse('theme:show_add_emploi')}?filiere_id={filiere_id}&semestre={semestre}&cycle={cycle}")
    
    # Nettoyer l'alerte de salle si elle existe
    if "salle_warning" in request.session:
        del request.session["salle_warning"]
        request.session.modified = True
    
    # Résultat final - Redirection selon le cycle
    if emplois_created > 0:
        if force_creation:
            messages.success(request, f'✅ Emploi du temps confirmé et enregistré avec succès ! ({emplois_created} créneau(x) créé(s) malgré la capacité insuffisante)')
        else:
            messages.success(request, f'✅ Emploi du temps enregistré avec succès ! ({emplois_created} créneau(x) créé(s))')
    else:
        messages.warning(request, 'ℹ️ Aucun créneau n\'a été créé. Vérifiez votre sélection.')
    
    # Redirection selon le cycle stocké dans la session
    return redirect('theme:emplois_temps', cycle=cycle)

@require_POST
def clear_salle_warning(request):
    """ Supprime la variable de session salle_warning après affichage du modal """
    if "salle_warning" in request.session:
        del request.session["salle_warning"]
        request.session.modified = True
    return JsonResponse({"status": "cleared"})
# ===================  EXPORTATION PDF DES EMPLOIS DU TEMPS POUR L'ADMIN =================== #
@admin_required
@login_required
def admin_export_pdf(request):
    """
    Exporter tous les emplois du temps en PDF pour l'admin
    avec la structure du fichier HTML et le design de l'image.
    """
    # Récupérer les paramètres de date depuis la requête GET
    date_debut_str = request.GET.get('date_debut')
    date_fin_str = request.GET.get('date_fin')
    cycle_filter = request.GET.get('cycle')  # Nouveau paramètre pour le cycle
    
    # Récupérer les données de base
    emplois = Emplois.objects.select_related(
        'salle__campus',
        'filiere',
        'enseignement'
    ).prefetch_related(
        'enseignement__ue',
        'enseignement__enseignant_responsable'
    ).all()
    
    # Filtrer par date si les paramètres sont fournis
    if date_debut_str and date_fin_str:
        try:
            date_debut = datetime.strptime(date_debut_str, '%Y-%m-%d').date()
            date_fin = datetime.strptime(date_fin_str, '%Y-%m-%d').date()
            
            # Filtrer les emplois par plage de dates
            emplois = emplois.filter(
                date_debut__lte=date_fin,
                date_fin__gte=date_debut
            )
        except ValueError:
            # En cas d'erreur de format de date, on ignore le filtrage
            pass
    
    # Filtrer par cycle si le paramètre est fourni
    if cycle_filter:
        # Supposons que le modèle Emplois a un champ 'cycle' ou une relation avec un cycle
        # Si le cycle est stocké dans le modèle Filiere, vous devrez ajuster cette partie
        emplois = emplois.filter(filiere__cycle=cycle_filter)
    
    # Grouper les emplois par salle
    emplois_par_salle = defaultdict(list)
    for emploi in emplois:
        emplois_par_salle[emploi.salle].append(emploi)

    # Vérifier s'il y a des emplois du temps à exporter
    if not emplois_par_salle:
        messages.warning(request, "Aucun emploi du temps à exporter pour la période sélectionnée.")
        return redirect('theme:emplois_temps')  # Rediriger vers la page des emplois du temps

    # Créer le PDF
    response = HttpResponse(content_type='application/pdf')
    
    # Nom du fichier avec les dates si filtré
    filename_parts = ["sug-emplois"]
    
    if date_debut_str and date_fin_str:
        filename_parts.append(f"{date_debut_str}-au-{date_fin_str}")
    
    if cycle_filter:
        filename_parts.append(f"cycle-{cycle_filter}")
    
    if len(filename_parts) > 1:
        filename = "-".join(filename_parts) + ".pdf"
    else:
        filename = "sug-tous-les-emplois.pdf"
    
    response['Content-Disposition'] = f'attachment; filename="{filename}"'

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4,
                          rightMargin=20, leftMargin=20,
                          topMargin=20, bottomMargin=20)

    # Styles
    styles = getSampleStyleSheet()

    # Créer un style centré pour le contenu des cellules
    centered_style = ParagraphStyle(
        'CenteredStyle',
        parent=styles['Normal'],
        fontSize=7,  # Taille réduite
        alignment=TA_CENTER,
        fontName='Helvetica',
        leading=9,   # Interligne réduit
    )

    # Style pour les horaires
    horaire_style = ParagraphStyle(
        'HoraireStyle',
        parent=styles['Normal'],
        fontSize=8,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold',
        leading=10,
    )

    # Style pour l'en-tête principal (inspiré de l'image)
    header_left_style = ParagraphStyle(
        'HeaderLeftStyle',
        parent=styles['Normal'],
        fontSize=8,
        alignment=TA_CENTER,
        spaceAfter=0,
        fontName='Helvetica'
    )

    header_right_style = ParagraphStyle(
        'HeaderRightStyle',
        parent=styles['Normal'],
        fontSize=8,
        alignment=TA_CENTER,
        spaceAfter=0,
        fontName='Helvetica'
    )

    subheader_style = ParagraphStyle(
        'SubHeaderStyle',
        parent=styles['Normal'],
        fontSize=10,
        alignment=TA_CENTER,
        spaceAfter=3,
        fontName='Helvetica'
    )

    title_style = ParagraphStyle(
        'TitleStyle',
        parent=styles['Heading1'],
        fontSize=14,
        alignment=TA_CENTER,
        spaceAfter=10,
        fontName='Helvetica-Bold',
        textColor=colors.HexColor('#000000'),
        backColor=colors.HexColor('#A9D0F5'),  # Couleur de fond bleue
    )

    room_style = ParagraphStyle(
        'RoomStyle',
        parent=styles['Heading2'],
        fontSize=13,
        alignment=TA_CENTER,
        spaceAfter=10,
        spaceBefore=15,
        fontName='Helvetica-Bold'
    )

    periode_style = ParagraphStyle(
        'PeriodeStyle',
        parent=styles['Normal'],
        fontSize=11,
        alignment=TA_CENTER,
        spaceAfter=8,
        fontName='Helvetica-Oblique'
    )

    # Fonction pour créer l'en-tête de chaque page
    def create_header():
        header_story = []
        
        # Logo
        try:
            logo_path = None
            possible_paths = [
                os.path.join(settings.BASE_DIR, 'public', 'static', 'img', 'logo.png'),
                os.path.join(settings.STATIC_ROOT, 'img', 'logo.png'),
                os.path.join(settings.BASE_DIR, 'static', 'img', 'logo.png'),
            ]
            
            if hasattr(settings, 'STATICFILES_DIRS'):
                for static_dir in settings.STATICFILES_DIRS:
                    possible_paths.append(os.path.join(static_dir, 'img', 'logo.png'))
            
            for path in possible_paths:
                if os.path.exists(path):
                    logo_path = path
                    break
            
            if logo_path:
                logo = Image(logo_path, width=125, height=40)
                logo.hAlign = 'CENTER'
                logo.keepAspectRatio = True
            else:
                logo = Spacer(1,1) # Placeholder if logo not found
                
        except Exception as e:
            logo = Spacer(1,1) # Placeholder if logo not found
            print(f"Erreur lors du chargement du logo: {e}")

        # En-tête bilingue
        header_data = [
            [
                Paragraph("RÉPUBLIQUE DU CAMEROUN<br/>PAIX – TRAVAIL – PATRIE", header_left_style),
                logo,
                Paragraph("REPUBLIC OF CAMEROON<br/>PEACE – WORK – FATHERLAND", header_right_style)
            ],
            [
                Paragraph("Université de Douala<br/>Faculté des Sciences", header_left_style),
                Spacer(1,1), # Placeholder for logo
                Paragraph("The University of Douala<br/>Faculty of Science", header_right_style)
            ]
        ]
        header_table = Table(header_data, colWidths=[2.5*inch, 1.5*inch, 2.5*inch])
        header_table.setStyle(TableStyle([
            ('ALIGN', (0,0), (0,-1), 'LEFT'),
            ('ALIGN', (1,0), (1,-1), 'CENTER'),
            ('ALIGN', (2,0), (2,-1), 'RIGHT'),
            ('VALIGN', (0,0), (-1,-1), 'TOP'),
            ('LEFTPADDING', (0,0), (-1,-1), 0),
            ('RIGHTPADDING', (0,0), (-1,-1), 0),
            ('TOPPADDING', (0,0), (-1,-1), 0),
            ('BOTTOMPADDING', (0,0), (-1,-1), 0),
        ]))
        header_story.append(header_table)
        header_story.append(Spacer(1, 10))

        header_story.append(Paragraph("Division de la Programmation et du Suivi des Activités Académiques", subheader_style))
        header_story.append(Paragraph("Division of Programming and Academic Activities Follow-up", subheader_style))
        header_story.append(Spacer(1, 10))
        
        # Ajouter la période d'export si des dates sont spécifiées
        title_text = "EMPLOI DU TEMPS - CM/TD"
        if date_debut_str and date_fin_str:
            title_text += f"<br/>Période: {date_debut_str} au {date_fin_str}"
        if cycle_filter:
            title_text += f"<br/>Cycle: {cycle_filter.upper()}"
            
        header_story.append(Paragraph(title_text, title_style))
        header_story.append(Spacer(1, 20))
        
        return header_story

    # Fonction pour créer le pied de page de chaque page
    def create_footer():
        footer_story = []
        
        footer_story.append(Spacer(1, 30))
        
        # Note en bas à gauche et signature
        current_date = date.today().strftime("%d %B %Y").upper()
        footer_table_data = [
            [
                Paragraph("<i>NB : Pour toute sollicitation, bien vouloir se rapprocher du secrétariat du VDP.</i>", styles['Normal']),
                Paragraph(f"DOYEN<br/><br/><br/>{current_date}", styles['Normal'])
            ]
        ]
        
        footer_table = Table(footer_table_data, colWidths=[4*inch, 2.5*inch])
        footer_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (0, 0), 'LEFT'),
            ('ALIGN', (1, 0), (1, 0), 'RIGHT'),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ]))
        
        footer_story.append(footer_table)
        
        return footer_story

    # Contenu du document
    story = []

    # Définir les jours
    jours = ['Lundi', 'Mardi', 'Mercredi', 'Jeudi', 'Vendredi', 'Samedi', 'Dimanche']

    # Tri des salles par nom pour un affichage cohérent
    sorted_salles = sorted(emplois_par_salle.keys(), key=lambda s: s.nom)

    for salle in sorted_salles:
        emplois_de_la_salle = emplois_par_salle[salle]

        # Ajouter l'en-tête pour chaque salle (chaque page)
        story.extend(create_header())

        # Titre de la salle
        story.append(Paragraph(f"Salle : {salle.nom} (Campus: {salle.campus.nom if hasattr(salle, 'campus') and salle.campus else 'N/A'}) ({salle.campus.localisation})", room_style))

        # Grouper les emplois par période (semestre, date_debut, date_fin)
        emplois_grouped_by_periode = defaultdict(list)
        for emploi in emplois_de_la_salle:
            key = f'Semestre {emploi.semestre} | {emploi.date_debut} au {emploi.date_fin}'
            emplois_grouped_by_periode[key].append(emploi)

        for periode, emplois_periode in emplois_grouped_by_periode.items():
            # Titre de la période
            story.append(Paragraph(f"Période : {periode}", periode_style))

            # Récupérer les horaires uniques pour cette période
            horaires = sorted(list(set(e.horaire for e in emplois_periode)))

            # Créer le tableau de l'emploi du temps
            table_data = [['Horaires'] + jours]

            # Remplir le tableau
            for horaire in horaires:
                row = [Paragraph(horaire, horaire_style)]  # Utiliser le style spécifique pour les horaires
                for jour_index, jour in enumerate(jours):
                    emploi_trouve = next((e for e in emplois_periode if e.horaire == horaire and e.jour_index == jour_index), None)

                    if emploi_trouve and emploi_trouve.enseignement:
                        cell_content = []
                        
                        # Code UE en haut (en gras)
                        ue_code = emploi_trouve.enseignement.ue.code if emploi_trouve.enseignement.ue else 'N/A'
                        cell_content.append(f"<b>{ue_code}</b>")
                        
                        # Option de l'UE (si elle existe)
                        if emploi_trouve.enseignement.ue.options:
                            cell_content.append(f"<font size='6'>{emploi_trouve.enseignement.ue.options}</font>")
                        
                        # Enseignants (nom puis prénom, séparés par " | ")
                        enseignants_list = []
                        for enseignant in emploi_trouve.enseignement.enseignant_responsable.all():
                            # Format: LAST_NAME First_Name
                            nom_complet = f"{enseignant.last_name} {enseignant.first_name}"
                            enseignants_list.append(nom_complet)
                        
                        if enseignants_list:
                            enseignants_str = " | ".join(enseignants_list)
                            cell_content.append(f"<font size='6'>{enseignants_str}</font>")
                        
                        # Créer le paragraphe avec tout le contenu centré
                        row.append(Paragraph('<br/>'.join(cell_content), centered_style))
                    else:
                        row.append(Paragraph('', centered_style))  # Cellule vide mais centrée
                table_data.append(row)

            # Créer et styliser le tableau
            table = Table(table_data, colWidths=[1.2*inch] + [0.9*inch]*7)
            table.setStyle(TableStyle([
                # En-tête du tableau
                ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
                ('VALIGN', (0, 0), (-1, 0), 'MIDDLE'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                
                # Première colonne (horaires)
                ('ALIGN', (0, 1), (0, -1), 'CENTER'),
                ('VALIGN', (0, 1), (0, -1), 'MIDDLE'),
                ('FONTNAME', (0, 1), (0, -1), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 1), (0, -1), 8),
                
                # Contenu du tableau (emploi du temps)
                ('ALIGN', (1, 1), (-1, -1), 'CENTER'),
                ('VALIGN', (1, 1), (-1, -1), 'MIDDLE'),
                ('FONTSIZE', (1, 1), (-1, -1), 7),
                
                # Bordures
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                
                # Espacement
                ('LEFTPADDING', (0, 0), (-1, -1), 3),
                ('RIGHTPADDING', (0, 0), (-1, -1), 3),
                ('TOPPADDING', (0, 0), (-1, -1), 3),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
            ]))

            story.append(table)
            story.append(Spacer(1, 15))

        # Ajouter le pied de page pour chaque salle
        story.extend(create_footer())

        # Saut de page entre les salles (sauf pour la dernière)
        if salle != sorted_salles[-1]:
            story.append(PageBreak())

    # Construire le PDF
    doc.build(story)

    pdf = buffer.getvalue()
    buffer.close()
    response.write(pdf)
    return response
#============================== gestionenseignants =======================
@teacher_required
@login_required
def visualiser_enseignements_enseignant(request):
    search_query = ''
    
    # Filtrer uniquement les enseignements de l'enseignant connecté
    enseignements_list = Enseignement.objects.prefetch_related(
        'ue', 'enseignant_responsable'
    ).filter(enseignant_responsable=request.user)
    
    if request.method == 'POST' and 'action' in request.POST:
        action = request.POST.get('action')
        
        if action == 'search':
            search_query = request.POST.get('query', '')
            enseignements_list = enseignements_list.filter(
                Q(ue__code__icontains=search_query) |
                Q(ue__denomination__icontains=search_query) |
                Q(semestre__icontains=search_query) |
                Q(ue__options__icontains=search_query)  # Recherche aussi dans les options
            )

    # Statistiques personnelles
    total_enseignements = enseignements_list.count()
    enseignements_par_semestre = enseignements_list.values('semestre').annotate(
        count=models.Count('id')
    ).order_by('semestre')
    

    # Calcul du volume horaire total
    total_volume_horaire = enseignements_list.aggregate(total=Sum('volume_horaire'))['total'] or 0
    total_volume_horaire_planifie = enseignements_list.aggregate(total=Sum('volume_horaire_planifie'))['total'] or 0

    context = {
        'enseignements': enseignements_list,
        'total_enseignements': total_enseignements,
        'total_volume_horaire': total_volume_horaire,
        'total_volume_horaire_planifie': total_volume_horaire_planifie,
        'enseignements_par_semestre': enseignements_par_semestre,
        'search_query': search_query,
    }
    
    return render(request, 'enseignantpage/page_enseignant.html', context)
# export PDF des enseignements d'un enseignant
@teacher_required
@login_required
def export_pdf_enseignements_enseignant(request):
    """
    Fonction pour exporter la liste des Enseignements d'un enseignant en PDF
    Conforme aux standards de la Faculté des Sciences de l'Université de Douala
    """
    try:
        # Récupérer uniquement les enseignements de l'enseignant connecté
        enseignements_list = Enseignement.objects.prefetch_related(
            'ue', 'enseignant_responsable'
        ).filter(enseignant_responsable=request.user).order_by('semestre', 'parcours')

        # Filtrer par semestre si le paramètre est présent dans la requête GET
        semestre = request.GET.get('semestre')
        if semestre:
            enseignements_list = enseignements_list.filter(semestre=semestre)
        
        # Créer la réponse HTTP pour le PDF
        response = HttpResponse(content_type='application/pdf')
        filename = f"mes_enseignements_{request.user.username}.pdf"
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        
        # Créer un buffer pour le PDF
        buffer = BytesIO()
        
        # Créer le document PDF en mode paysage pour accommoder plus de colonnes
        doc = SimpleDocTemplate(buffer, pagesize=landscape(A4), 
                            rightMargin=1.5*cm, leftMargin=1.5*cm, 
                            topMargin=2*cm, bottomMargin=2*cm)
        
        # Obtenir les styles par défaut
        styles = getSampleStyleSheet()
        
        # Créer des styles personnalisés conformes aux standards universitaires
        # En-tête institutionnel
        institution_style = ParagraphStyle(
            'InstitutionStyle',
            parent=styles['Normal'],
            fontSize=14,
            alignment=TA_CENTER,
            spaceAfter=6,
            fontName='Helvetica-Bold',
            textColor=colors.HexColor('#1a365d')  # Bleu institutionnel
        )
        
        # Sous-titre institutionnel
        sub_institution_style = ParagraphStyle(
            'SubInstitutionStyle',
            parent=styles['Normal'],
            fontSize=12,
            alignment=TA_CENTER,
            spaceAfter=20,
            fontName='Helvetica',
            textColor=colors.HexColor('#2d3748')
        )
        
        # Titre du document
        title_style = ParagraphStyle(
            'TitleStyle',
            parent=styles['Heading1'],
            fontSize=18,
            alignment=TA_CENTER,
            spaceAfter=30,
            spaceBefore=20,
            fontName='Helvetica-Bold',
            textColor=colors.HexColor('#1a365d'),
            borderWidth=2,
            borderColor=colors.HexColor('#1a365d'),
            borderPadding=10
        )
        
        # Style pour les informations de génération
        info_style = ParagraphStyle(
            'InfoStyle',
            parent=styles['Normal'],
            fontSize=10,
            alignment=TA_RIGHT,
            spaceAfter=20,
            fontName='Helvetica-Oblique',
            textColor=colors.HexColor('#4a5568')
        )
        
        # Style pour le pied de page
        footer_style = ParagraphStyle(
            'FooterStyle',
            parent=styles['Normal'],
            fontSize=9,
            alignment=TA_CENTER,
            spaceBefore=30,
            fontName='Helvetica',
            textColor=colors.HexColor('#718096')
        )
        
        # Style pour les cellules d'en-tête
        header_style = ParagraphStyle(
            'HeaderStyle',
            parent=styles['Normal'],
            fontSize=10,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold',
            textColor=colors.white,
            wordWrap=None
        )
        
        # Style pour les cellules de données avec texte qui wrap
        cell_style = ParagraphStyle(
            'CellStyle',
            parent=styles['Normal'],
            fontSize=9,
            alignment=TA_LEFT,
            fontName='Helvetica',
            textColor=colors.HexColor('#2d3748'),
            wordWrap='CJK'  # Permet le retour à la ligne
        )
        
        # Style pour les cellules centrées
        cell_center_style = ParagraphStyle(
            'CellCenterStyle',
            parent=cell_style,
            alignment=TA_CENTER
        )
        
        # Contenu du document
        story = []
        
        # En-tête officiel de l'institution
        story.append(Paragraph("RÉPUBLIQUE DU CAMEROUN", institution_style))
        story.append(Paragraph("Paix - Travail - Patrie", sub_institution_style))
        story.append(Paragraph("UNIVERSITÉ DE DOUALA", institution_style))
        story.append(Paragraph("FACULTÉ DES SCIENCES", institution_style))
        story.append(Spacer(1, 0.5*cm))
        
        # Logo de l'université (si disponible)
        try:
            logo_path = os.path.join(settings.STATIC_ROOT, 'img', 'logo.png')
            if os.path.exists(logo_path):
                logo = Image(logo_path, width=3*cm, height=3*cm)
                logo.hAlign = 'CENTER'
                story.append(logo)
                story.append(Spacer(1, 0.5*cm))
        except:
            # Si pas de logo, ajouter un espace
            story.append(Spacer(1, 1*cm))
        
        # Titre du document avec nom de l'enseignant
        title = Paragraph("MES ENSEIGNEMENTS - FICHE PERSONNELLE", title_style)
        story.append(title)
        
        # Informations de l'enseignant
        enseignant_info_style = ParagraphStyle(
            'EnseignantInfoStyle',
            parent=styles['Normal'],
            fontSize=12,
            alignment=TA_CENTER,
            spaceAfter=15,
            fontName='Helvetica-Bold',
            textColor=colors.HexColor('#2d3748')
        )
        
        enseignant_info = Paragraph(
            f"Enseignant: {request.user.get_full_name()}<br/>"
            f"Matricule: {request.user.username}",
            enseignant_info_style
        )
        story.append(enseignant_info)
        
        # Informations de génération
        from datetime import datetime
        date_str = datetime.now().strftime("%d/%m/%Y à %H:%M")
        info_text = Paragraph(f"Document généré le {date_str}", info_style)
        story.append(info_text)
        story.append(Spacer(1, 0.8*cm))
        
        # Tableau des enseignements avec style professionnel
        if enseignements_list:
            # Préparer les données du tableau
            table_data = [[
                Paragraph('UE(s)', header_style),
                Paragraph('SEMESTRE', header_style),
                Paragraph('VOL. HORAIRE', header_style),
                Paragraph('ÉTUDIANTS', header_style),
                Paragraph('ANNÉE', header_style),
                Paragraph('PARCOURS', header_style),
                Paragraph('TYPE(S) UE', header_style)
            ]]
            
            for enseignement in enseignements_list:
                # Récupérer les UEs (ManyToMany)
                ues_info = []
                ues_types = []
                for ue in enseignement.ue.all():
                    ues_info.append(f"{ue.code} - {ue.denomination}")
                    ues_types.append(ue.get_type_ue_display() if hasattr(ue, 'get_type_ue_display') else str(ue.type_ue))
                
                ues_text = "<br/>".join(ues_info) if ues_info else 'Non spécifié'
                types_text = "<br/>".join(ues_types) if ues_types else 'Non spécifié'
                
                table_data.append([
                    Paragraph(ues_text, cell_style),
                    Paragraph(enseignement.semestre or 'Non spécifié', cell_center_style),
                    Paragraph(f"{enseignement.volume_horaire}h" if enseignement.volume_horaire else '0h', cell_center_style),
                    Paragraph(str(enseignement.nombre_etudiants) if enseignement.nombre_etudiants else '0', cell_center_style),
                    Paragraph(enseignement.annee_academique or 'Non spécifié', cell_center_style),
                    Paragraph(types_text, cell_center_style)
                ])
            
            # Créer le tableau avec largeurs optimisées pour le format paysage
            col_widths = [6*cm, 2.5*cm, 2.5*cm, 2*cm, 3*cm, 4*cm, 3*cm]
            enseignements_table = Table(table_data, colWidths=col_widths, repeatRows=1)
            
            # Style du tableau conforme aux standards universitaires
            enseignements_table.setStyle(TableStyle([
                # En-têtes - Style institutionnel
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a365d')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('TOPPADDING', (0, 0), (-1, 0), 12),
                ('VALIGN', (0, 0), (-1, 0), 'MIDDLE'),
                
                # Données - Style professionnel
                ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
                ('FONTSIZE', (0, 1), (-1, -1), 9),
                ('BACKGROUND', (0, 1), (-1, -1), colors.white),
                ('TEXTCOLOR', (0, 1), (-1, -1), colors.HexColor('#2d3748')),
                ('ALIGN', (1, 1), (3, -1), 'CENTER'),  # Semestre, Vol. Horaire, Étudiants
                ('ALIGN', (4, 1), (4, -1), 'CENTER'),  # Année
                ('ALIGN', (6, 1), (6, -1), 'CENTER'),  # Type UE
                ('VALIGN', (0, 1), (-1, -1), 'TOP'),
                ('LEFTPADDING', (0, 1), (-1, -1), 4),
                ('RIGHTPADDING', (0, 1), (-1, -1), 4),
                ('TOPPADDING', (0, 1), (-1, -1), 6),
                ('BOTTOMPadding', (0, 1), (-1, -1), 6),
                
                # Bordures professionnelles
                ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
                ('LINEBELOW', (0, 0), (-1, 0), 2, colors.HexColor('#1a365d')),
                
                # Alternance des couleurs de fond pour la lisibilité
                ('BACKGROUND', (0, 1), (-1, -1), colors.white),
            ]))
            
            # Ajouter l'alternance de couleurs pour les lignes paires
            for i in range(1, len(table_data)):
                if i % 2 == 0:
                    enseignements_table.setStyle(TableStyle([
                        ('BACKGROUND', (0, i), (-1, i), colors.HexColor('#f7fafc')),
                    ]))
            
            story.append(enseignements_table)
            
            # Résumé avec style professionnel
            story.append(Spacer(1, 0.8*cm))
            
            # Calculer les statistiques personnelles
            total_enseignements = enseignements_list.count()
            total_volume_horaire = sum(enseignement.volume_horaire for enseignement in enseignements_list if enseignement.volume_horaire)
            total_etudiants = sum(enseignement.nombre_etudiants for enseignement in enseignements_list if enseignement.nombre_etudiants)
            
            # Compter par semestre
            enseignements_par_semestre = {}
            for enseignement in enseignements_list:
                semestre = enseignement.semestre or 'Non spécifié'
                enseignements_par_semestre[semestre] = enseignements_par_semestre.get(semestre, 0) + 1
            
            # Compter par année académique
            enseignements_par_annee = {}
            for enseignement in enseignements_list:
                annee = enseignement.annee_academique or 'Non spécifié'
                enseignements_par_annee[annee] = enseignements_par_annee.get(annee, 0) + 1
            
            # Compter par parcours
            enseignements_par_parcours = {}
            for enseignement in enseignements_list:
                parcours = enseignement.parcours or 'Non spécifié'
                enseignements_par_parcours[parcours] = enseignements_par_parcours.get(parcours, 0) + 1
            
            # Cadre pour le résumé personnel
            summary_style = ParagraphStyle(
                'SummaryStyle',
                parent=styles['Normal'],
                fontSize=11,
                alignment=TA_LEFT,
                fontName='Helvetica',
                textColor=colors.HexColor('#1a365d'),
                borderWidth=1,
                borderColor=colors.HexColor('#1a365d'),
                borderPadding=12,
                backColor=colors.HexColor('#f7fafc')
            )
            
            summary_text = f"""
            <b>RÉSUMÉ PERSONNEL DES ENSEIGNEMENTS</b><br/>
            • Total de mes enseignements: <b>{total_enseignements}</b><br/>
            • Total volume horaire: <b>{total_volume_horaire}h</b><br/>
            • Total d'étudiants encadrés: <b>{total_etudiants}</b><br/>
            • Répartition par semestre:<br/>
            """
            
            for semestre, count in enseignements_par_semestre.items():
                summary_text += f"   - {semestre}: {count} enseignement(s)<br/>"
            
            summary_text += "<br/>• Répartition par année académique:<br/>"
            for annee, count in enseignements_par_annee.items():
                summary_text += f"   - {annee}: {count} enseignement(s)<br/>"
            
            summary_text += "<br/>• Répartition par parcours:<br/>"
            for parcours, count in enseignements_par_parcours.items():
                summary_text += f"   - {parcours}: {count} enseignement(s)<br/>"
            
            summary_paragraph = Paragraph(summary_text, summary_style)
            story.append(summary_paragraph)
            
        else:
            # Message si aucun enseignement
            no_data_style = ParagraphStyle(
                'NoDataStyle',
                parent=styles['Normal'],
                fontSize=12,
                alignment=TA_CENTER,
                fontName='Helvetica-Oblique',
                textColor=colors.HexColor('#e53e3e'),
                borderWidth=1,
                borderColor=colors.HexColor('#e53e3e'),
                borderPadding=15
            )
            no_data_text = Paragraph("AUCUN ENSEIGNEMENT ATTRIBUÉ", no_data_style)
            story.append(no_data_text)
        
        # Pied de page officiel
        story.append(Spacer(1, 1.5*cm))
        
        # Ligne de séparation
        line_style = ParagraphStyle(
            'LineStyle',
            parent=styles['Normal'],
            alignment=TA_CENTER,
            borderWidth=0.5,
            borderColor=colors.HexColor('#1a365d')
        )
        story.append(Paragraph("", line_style))
        story.append(Spacer(1, 0.3*cm))
        
        # Informations de contact
        footer_text = Paragraph(
            "Faculté des Sciences - Université de Douala<br/>"
            "Service de la Scolarité<br/>"
            "Campus PK17, Douala - Cameroun<br/>"
            "Tél: +237 233 40 47 05 | Email: scolarite@univ-douala.cm<br/>"
            "<i>Document généré automatiquement par le système de gestion pédagogique</i>", 
            footer_style
        )
        story.append(footer_text)
        
        # Construire le PDF
        doc.build(story)
        
        # Obtenir le PDF du buffer
        pdf = buffer.getvalue()
        buffer.close()
        
        # Retourner la réponse
        response.write(pdf)
        return response
        
    except Exception as e:
        # Log de l'erreur
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Erreur lors de la génération du PDF des enseignements: {str(e)}")
        
        return HttpResponse(
            f"Erreur lors de la génération du PDF: {str(e)}", 
            status=500,
            content_type='text/plain; charset=utf-8'
        )

# exporter emplois enseignant 
@teacher_required
@login_required
def enseignant_emplois_export_pdf(request):
    """
    Exporter les emplois du temps de l'enseignant connecté en PDF
    avec le design de l'export admin.
    """
    enseignant = request.user
    date_debut_str = request.GET.get('date_debut')
    date_fin_str = request.GET.get('date_fin')

    emplois = Emplois.objects.select_related(
        'salle__campus', 'filiere', 'enseignement__ue'
    ).prefetch_related(
        'enseignement__enseignant_responsable'
    ).filter(enseignement__enseignant_responsable=enseignant)

    if date_debut_str and date_fin_str:
        try:
            date_debut = datetime.strptime(date_debut_str, '%Y-%m-%d').date()
            date_fin = datetime.strptime(date_fin_str, '%Y-%m-%d').date()
            emplois = emplois.filter(date_debut__lte=date_fin, date_fin__gte=date_debut)
        except ValueError:
            pass
    else:
        derniere_periode = emplois.order_by('-date_fin').first()
        if derniere_periode:
            emplois = emplois.filter(
                date_debut=derniere_periode.date_debut,
                date_fin=derniere_periode.date_fin
            )

    emplois_par_salle = defaultdict(list)
    for emploi in emplois:
        emplois_par_salle[emploi.salle].append(emploi)

    if not emplois_par_salle:
        messages.warning(request, "Aucun emploi du temps à exporter.")
        return redirect('theme:mes_emplois_temps')

    response = HttpResponse(content_type='application/pdf')
    filename = f"emplois_temps_{enseignant.username}_recent.pdf"
    if date_debut_str and date_fin_str:
        filename = f"emplois_temps_{enseignant.username}_{date_debut_str}_au_{date_fin_str}.pdf"
    response['Content-Disposition'] = f'attachment; filename="{filename}"'

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=20, leftMargin=20, topMargin=20, bottomMargin=20)

    styles = getSampleStyleSheet()
    centered_style = ParagraphStyle('CenteredStyle', parent=styles['Normal'], fontSize=7, alignment=TA_CENTER, fontName='Helvetica', leading=9)
    horaire_style = ParagraphStyle('HoraireStyle', parent=styles['Normal'], fontSize=8, alignment=TA_CENTER, fontName='Helvetica-Bold', leading=10)
    header_left_style = ParagraphStyle('HeaderLeftStyle', parent=styles['Normal'], fontSize=8, alignment=TA_CENTER, spaceAfter=0, fontName='Helvetica')
    header_right_style = ParagraphStyle('HeaderRightStyle', parent=styles['Normal'], fontSize=8, alignment=TA_CENTER, spaceAfter=0, fontName='Helvetica')
    subheader_style = ParagraphStyle('SubHeaderStyle', parent=styles['Normal'], fontSize=10, alignment=TA_CENTER, spaceAfter=3, fontName='Helvetica')
    title_style = ParagraphStyle('TitleStyle', parent=styles['Heading1'], fontSize=14, alignment=TA_CENTER, spaceAfter=10, fontName='Helvetica-Bold', textColor=colors.HexColor('#000000'), backColor=colors.HexColor('#A9D0F5'))
    room_style = ParagraphStyle('RoomStyle', parent=styles['Heading2'], fontSize=13, alignment=TA_CENTER, spaceAfter=10, spaceBefore=15, fontName='Helvetica-Bold')
    periode_style = ParagraphStyle('PeriodeStyle', parent=styles['Normal'], fontSize=11, alignment=TA_CENTER, spaceAfter=8, fontName='Helvetica-Oblique')

    def create_header():
        header_story = []
        logo = None
        try:
            logo_path = finders.find('img/logo.png')
            if logo_path:
                logo = Image(logo_path, width=125, height=40)
                logo.hAlign = 'CENTER'
                logo.keepAspectRatio = True
        except Exception as e:
            print(f"Erreur chargement logo: {e}")

        header_data = [
            [Paragraph("RÉPUBLIQUE DU CAMEROUN<br/>PAIX – TRAVAIL – PATRIE", header_left_style), logo or Spacer(1,1), Paragraph("REPUBLIC OF CAMEROON<br/>PEACE – WORK – FATHERLAND", header_right_style)],
            [Paragraph("Université de Douala<br/>Faculté des Sciences", header_left_style), "", Paragraph("The University of Douala<br/>Faculty of Science", header_right_style)]
        ]
        header_table = Table(header_data, colWidths=[2.5*inch, 1.5*inch, 2.5*inch])
        header_table.setStyle(TableStyle([
            ('ALIGN', (0,0), (0,-1), 'LEFT'), ('ALIGN', (1,0), (1,-1), 'CENTER'), ('ALIGN', (2,0), (2,-1), 'RIGHT'),
            ('VALIGN', (0,0), (-1,-1), 'TOP'), ('LEFTPADDING', (0,0), (-1,-1), 0), ('RIGHTPADDING', (0,0), (-1,-1), 0),
        ]))
        header_story.append(header_table)
        header_story.append(Spacer(1, 10))
        header_story.append(Paragraph("Division de la Programmation et du Suivi des Activités Académiques", subheader_style))
        header_story.append(Paragraph("Division of Programming and Academic Activities Follow-up", subheader_style))
        header_story.append(Spacer(1, 10))
        
        title_text = f"EMPLOI DU TEMPS PERSONNEL - {enseignant.last_name.upper()} {enseignant.first_name}"
        if date_debut_str and date_fin_str:
            title_text += f"<br/>Période: {date_debut_str} au {date_fin_str}"
        header_story.append(Paragraph(title_text, title_style))
        header_story.append(Spacer(1, 20))
        return header_story

    def create_footer():
        footer_story = []
        footer_story.append(Spacer(1, 30))
        current_date = date.today().strftime("%d %B %Y").upper()
        footer_table_data = [
            [Paragraph("<i>NB : Pour toute sollicitation, bien vouloir se rapprocher du secrétariat du VDP.</i>", styles['Normal']), Paragraph(f"DOYEN<br/><br/><br/>{current_date}", styles['Normal'])]
        ]
        footer_table = Table(footer_table_data, colWidths=[4*inch, 2.5*inch])
        footer_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (0, 0), 'LEFT'), ('ALIGN', (1, 0), (1, 0), 'RIGHT'), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ]))
        footer_story.append(footer_table)
        return footer_story

    story = []
    jours = ['Lundi', 'Mardi', 'Mercredi', 'Jeudi', 'Vendredi', 'Samedi', 'Dimanche']
    sorted_salles = sorted(emplois_par_salle.keys(), key=lambda s: s.nom)

    for i, salle in enumerate(sorted_salles):
        story.extend(create_header())
        story.append(Paragraph(f"Salle : {salle.nom} (Campus: {salle.campus.nom if salle.campus else 'N/A'}) ({salle.campus.localisation if salle.campus else 'N/A'})", room_style))
        
        emplois_de_la_salle = emplois_par_salle[salle]
        emplois_grouped_by_periode = defaultdict(list)
        for emploi in emplois_de_la_salle:
            key = f'Semestre {emploi.semestre} | {emploi.date_debut.strftime("%d/%m/%Y")} au {emploi.date_fin.strftime("%d/%m/%Y")}'
            emplois_grouped_by_periode[key].append(emploi)

        for periode, emplois_periode in emplois_grouped_by_periode.items():
            story.append(Paragraph(f"Période : {periode}", periode_style))
            horaires = sorted(list(set(e.horaire for e in emplois_periode)))
            table_data = [['Horaires'] + jours]

            for horaire in horaires:
                row = [Paragraph(horaire, horaire_style)]
                for jour_index in range(7):
                    emploi_trouve = next((e for e in emplois_periode if e.horaire == horaire and e.jour_index == jour_index), None)
                    if emploi_trouve and emploi_trouve.enseignement:
                        cell_content = []
                        ue_code = emploi_trouve.enseignement.ue.code if emploi_trouve.enseignement.ue else 'N/A'
                        cell_content.append(f"<b>{ue_code}</b>")
                        if emploi_trouve.enseignement.ue.options:
                            cell_content.append(f"<font size='6'>{emploi_trouve.enseignement.ue.options}</font>")
                        filiere_display = emploi_trouve.filiere.nom if emploi_trouve.filiere else 'N/A'
                        niveau_display = emploi_trouve.filiere.niveau if emploi_trouve.filiere and emploi_trouve.filiere.niveau else 'N/A'
                        cell_content.append(f"Filière: {filiere_display} - Niveau: {niveau_display}")
                        row.append(Paragraph('<br/>'.join(cell_content), centered_style))
                    else:
                        row.append(Paragraph('', centered_style))
                table_data.append(row)

            table = Table(table_data, colWidths=[1.2*inch] + [0.9*inch]*7)
            table.setStyle(TableStyle([
                ('ALIGN', (0,0), (-1,0), 'CENTER'), ('VALIGN', (0,0), (-1,0), 'MIDDLE'), ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'), ('FONTSIZE', (0,0), (-1,0), 10),
                ('ALIGN', (0,1), (0,-1), 'CENTER'), ('VALIGN', (0,1), (0,-1), 'MIDDLE'), ('FONTNAME', (0,1), (0,-1), 'Helvetica-Bold'), ('FONTSIZE', (0,1), (0,-1), 8),
                ('ALIGN', (1,1), (-1,-1), 'CENTER'), ('VALIGN', (1,1), (-1,-1), 'MIDDLE'), ('FONTSIZE', (1,1), (-1,-1), 7),
                ('GRID', (0,0), (-1,-1), 1, colors.black),
                ('LEFTPADDING', (0,0), (-1,-1), 3), ('RIGHTPADDING', (0,0), (-1,-1), 3), ('TOPPADDING', (0,0), (-1,-1), 3), ('BOTTOMPADDING', (0,0), (-1,-1), 3),
            ]))
            story.append(table)
            story.append(Spacer(1, 15))

        story.extend(create_footer())
        if i < len(sorted_salles) - 1:
            story.append(PageBreak())

    doc.build(story)
    pdf = buffer.getvalue()
    buffer.close()
    response.write(pdf)
    return response

# Vue pour l'exportation PDF des emplois du temps de l'enseignant
@require_http_methods(["GET"])
@login_required
def exporter_mes_emplois_pdf(request):
    """
    Vue Django pour générer le PDF des emplois du temps de l'enseignant connecté
    """
    try:
        return enseignant_emplois_export_pdf(request)
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Erreur lors de la génération du PDF des emplois du temps: {str(e)}")
        
        return HttpResponse(
            f"Erreur lors de la génération du PDF: {str(e)}", 
            status=500,
            content_type='text/plain; charset=utf-8'
        )

# Vue pour l'exportation PDF des enseignements de l'enseignant
@require_http_methods(["GET"])
@login_required
def exporter_mes_enseignements_pdf(request):
    """
    Vue Django pour générer le PDF des Enseignements de l'enseignant connecté
    """
    try:
        return export_pdf_enseignements_enseignant(request)
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Erreur lors de la génération du PDF des enseignements: {str(e)}")
        
        return HttpResponse(
            f"Erreur lors de la génération du PDF: {str(e)}", 
            status=500,
            content_type='text/plain; charset=utf-8'
        )


@teacher_required
@login_required
def mes_emplois_temps_teacher(request):
    """
    Afficher les emplois du temps par salle pour les enseignants (lecture seule)
    Seulement les emplois de la filière de l'étudiant
    """
    # Get only schedules for the current teacher
    emplois_qs = Emplois.objects.select_related(
        'enseignement', 'filiere', 'salle'
    ).prefetch_related(
        'enseignement__ue',
        'enseignement__enseignant_responsable'
    ).filter(
        enseignement__enseignant_responsable=request.user
    ).order_by('salle__nom', 'date_debut', 'jour_index', 'horaire').distinct()

    # Handle filtering by room (salle)
    salle_id = request.GET.get('salle_id')
    if salle_id and salle_id != 'None':
        emplois_qs = emplois_qs.filter(salle__id=salle_id)

    # Get all rooms for the filter dropdown (only those with teacher's schedules)
    salle_ids_with_teacher_emplois = Emplois.objects.filter(enseignement__enseignant_responsable=request.user).values_list('salle__id', flat=True).distinct()
    all_salles_for_filter = Salle.objects.filter(id__in=salle_ids_with_teacher_emplois).order_by('nom')
    
    # Get the salles that actually have schedules based on the (potentially filtered) queryset
    salle_ids_with_emplois = emplois_qs.values_list('salle__id', flat=True).distinct()
    salles_to_display = Salle.objects.filter(id__in=salle_ids_with_emplois).order_by('nom')

    # Récupérer les périodes disponibles pour l'enseignant
    mes_periodes = Emplois.objects.filter(
        enseignement__enseignant_responsable=request.user
    ).values('date_debut', 'date_fin').distinct().order_by('-date_fin')
    
    mes_periodes_disponibles = []
    for periode in mes_periodes:
        mes_periodes_disponibles.append({
            'debut': periode['date_debut'],
            'fin': periode['date_fin'],
            'label': f"{periode['date_debut']} au {periode['date_fin']}"
        })

    jours_noms = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"]
    
    for salle in salles_to_display:
        emplois_salle = emplois_qs.filter(salle=salle)
        
        emplois_par_periode = defaultdict(lambda: {
            'horaires': set(),
            'grille': defaultdict(lambda: defaultdict(lambda: None))
        })

        for emploi in emplois_salle:
            periode_key = f"Semestre {emploi.semestre} | {emploi.date_debut.strftime('%d/%m/%Y')} - {emploi.date_fin.strftime('%d/%m/%Y')}"
            
            # Formater l'horaire pour l'affichage avec les minutes
            horaire_formate = formater_horaire_affichage(emploi.horaire)
            
            emplois_par_periode[periode_key]['horaires'].add(horaire_formate)
            emplois_par_periode[periode_key]['grille'][horaire_formate][emploi.jour_index] = emploi

        salle.emplois_par_periode = {}
        for periode, data in emplois_par_periode.items():
            # Trier les horaires par heure de début en utilisant une fonction de conversion
            def convertir_horaire_en_minutes(horaire_str):
                """Convertit un horaire string en minutes pour le tri"""
                try:
                    # Extraire l'heure de début
                    debut_str = horaire_str.split(' - ')[0].strip()
                    
                    # Gérer différents formats d'heure
                    if 'h' in debut_str:
                        if 'h30' in debut_str:
                            # Format avec demi-heure (ex: 10h30)
                            heures = int(debut_str.split('h')[0])
                            minutes = 30
                        else:
                            # Format standard (ex: 7h, 10h)
                            heures = int(debut_str.split('h')[0])
                            minutes = 0
                    else:
                        # Format numérique simple (ex: 7, 10, 13)
                        heures = int(debut_str)
                        minutes = 0
                    
                    return heures * 60 + minutes
                except (ValueError, IndexError):
                    return 0
            
            # Trier les horaires chronologiquement
            sorted_horaires = sorted(
                list(data['horaires']), 
                key=convertir_horaire_en_minutes
            )
            
            table_rows = []
            for horaire in sorted_horaires:
                row = {'horaire': horaire, 'jours': []}
                for jour_index in range(7):
                    emploi = data['grille'][horaire].get(jour_index)
                    row['jours'].append(emploi)
                table_rows.append(row)
            
            salle.emplois_par_periode[periode] = {'table': table_rows}

        # Add the first period as a separate attribute
        try:
            salle.first_periode = list(salle.emplois_par_periode.items())[0]
        except IndexError:
            salle.first_periode = None

    total_emplois = emplois_qs.count()
    
    context = {
        'user': request.user,
        'salles': salles_to_display,
        'all_salles': all_salles_for_filter,
        'student_filiere': getattr(request.user, 'filiere', None),
        'selected_salle_id': int(salle_id) if salle_id and salle_id != 'None' else None,
        'total_salles': all_salles_for_filter.count(),
        'total_emplois': total_emplois,
        'salles_occupees': salles_to_display.count(),
        'emplois_enseignant': total_emplois,
        'jours': range(7),
        'jours_noms': jours_noms,
        'is_student_view': False,
        'mes_periodes_disponibles': mes_periodes_disponibles,  # Ajout des périodes disponibles
    }
    
    return render(request, 'enseignantpage/emplois.html', context)



# ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++  pages etudiants    +++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++



@student_required
@login_required
def page_etudiant(request):
    filieres = Filiere.objects.all().order_by('nom', 'niveau')

    # Positions réelles des campus de Douala
    CAMPUS_POSITIONS = {
        "logbessou": [4.0919, 9.80347],
        "campus 1 pk 17": [4.0919, 9.80347],
        "campus pk 17": [4.0919, 9.80347],
        "polytechnique": [4.0919, 9.80347],
        "enspd": [4.0919, 9.80347],
        "campus 1": [4.0919, 9.80347],
        "campus principal": [4.055866, 9.733730],
        "essec": [4.055866, 9.733730],
        "ange raphaël": [4.055866, 9.733730],
        "enset": [4.0569, 9.7434],
        "enset ndogbong": [4.0569, 9.7434],
        "campus ndog-bong": [4.05636, 9.74355],
        "campus 2": [4.05636, 9.74355],
    }

    # Prepare data for the campus map
    campus_qs = Campus.objects.annotate(
        salle_count=Count('salle'),
        total_capacity=Sum('salle__capacite')
    ).filter(salle_count__gt=0)

    campus_list = []
    for campus in campus_qs:
        location = None
        try:
            if campus.localisation and ',' in campus.localisation:
                lat, lng = map(float, campus.localisation.split(','))
                location = [lat, lng]
        except (ValueError, AttributeError, TypeError):
            campus_nom_lower = campus.nom.lower().strip()
            location = CAMPUS_POSITIONS.get(campus_nom_lower)
            
            if not location:
                for key, pos in CAMPUS_POSITIONS.items():
                    if key in campus_nom_lower:
                        location = pos
                        break
            
            if not location:
                continue

        campus_list.append({
            'label': campus.nom,
            'salles': campus.salle_count or 0,
            'etudiants': campus.total_capacity or 0,
            'localisation': location,
        })

    # Calculate occupation
    if campus_list:
        max_salles = max((c['salles'] for c in campus_list if c['salles'] is not None), default=1)
        if max_salles == 0:
            max_salles = 1
    else:
        max_salles = 1

    for campus in campus_list:
        campus['occupation'] = round(((campus['salles'] or 0) / max_salles) * 100)

    campus_data_for_js = {
        'labels': [c['label'] for c in campus_list],
        'occupation': [c['occupation'] for c in campus_list],
        'etudiants': [c['etudiants'] for c in campus_list],
        'salles': [c['salles'] for c in campus_list],
        'localisations': [c['localisation'] for c in campus_list],
    }

    # ========== RÉCUPÉRATION CORRIGÉE DES INDISPONIBILITÉS ==========
    
    # Récupérer la filière de l'étudiant connecté
    etudiant_filiere = request.user.filiere
    
    indisponibilites = []
    today = date.today()
    
    if etudiant_filiere:
        print(f"DEBUG: Étudiant {request.user.username} a la filière : {etudiant_filiere.nom} - {etudiant_filiere.niveau}")
        # Filtrer les enseignements par le nom et le niveau de la filière de l'étudiant (insensible à la casse)
        enseignements_filiere = Enseignement.objects.filter(
            ue__filiere__nom__iexact=etudiant_filiere.nom,
            ue__filiere__niveau__iexact=etudiant_filiere.niveau
        ).select_related('ue', 'ue__filiere')
        
        print(f"DEBUG: {enseignements_filiere.count()} enseignements trouvés pour cette filière.")

        # Récupérer les indisponibilités liées à ces enseignements
        indisponibilites = Indisponibilite.objects.filter(
            enseignement__in=enseignements_filiere
        ).select_related(
            'enseignement__ue__filiere',
            'enseignant'
        ).order_by('date_debut')[:20]  # Limiter à 20 résultats
        
        print(f"✓ {indisponibilites.count()} indisponibilités trouvées pour {etudiant_filiere.nom} - {etudiant_filiere.niveau}")
        
        # Debug: Afficher les indisponibilités trouvées
        for indispo in indisponibilites:
            print(f"  - {indispo.enseignement.ue.denomination} ({indispo.enseignement.ue.filiere.niveau}) par {indispo.enseignant.get_full_name()}")
    else:
        print(f"✗ Étudiant sans filière assignée")

    context = {
        'filieres': filieres,
        'campus_data_json': json.dumps(campus_data_for_js),
        'indisponibilites': indisponibilites,
        'etudiant_filiere': etudiant_filiere,
        'today': today,
    }
    return render(request, 'etudiantpage/page_etudiant.html', context)


@student_required
@login_required
def mes_emplois_temps_student(request):
    """
    Afficher les emplois du temps par salle pour les étudiants (lecture seule)
    Seulement les emplois de la filière de l'étudiant
    """
    if not request.user.filiere:
        messages.warning(request, "Vous n'êtes pas associé à une filière. Veuillez contacter l'administration.")
        return render(request, 'etudiantpage/emplois.html', {
            'user': request.user,
            'salles': [],
            'all_salles': [],
            'student_filiere': None,
            'total_salles': 0,
            'total_emplois': 0,
            'salles_occupees': 0,
            'jours': range(7),
            'jours_noms': ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"],
            'is_student_view': True,
        })
    
    student_filiere = request.user.filiere
    emplois_qs = Emplois.objects.select_related(
        'enseignement', 'filiere', 'salle'
    ).prefetch_related(
        'enseignement__ue',
        'enseignement__enseignant_responsable'
    ).filter(
        filiere=student_filiere
    ).order_by('salle__nom', 'date_debut', 'jour_index', 'horaire').distinct()

    salle_id = request.GET.get('salle_id')
    if salle_id:
        emplois_qs = emplois_qs.filter(salle__id=salle_id)

    all_salles_for_filter = Salle.objects.filter(
        emplois__filiere=student_filiere
    ).distinct().order_by('nom')
    
    salle_ids_with_emplois = emplois_qs.values_list('salle__id', flat=True).distinct()
    salles_to_display = Salle.objects.filter(id__in=salle_ids_with_emplois).order_by('nom')

    # Récupérer les périodes disponibles pour la filière de l'étudiant
    student_periodes = emplois_qs.values('date_debut', 'date_fin').distinct().order_by('-date_fin')
    
    student_periodes_disponibles = []
    for periode in student_periodes:
        student_periodes_disponibles.append({
            'debut': periode['date_debut'],
            'fin': periode['date_fin'],
            'label': f"{periode['date_debut'].strftime('%d/%m/%Y')} au {periode['date_fin'].strftime('%d/%m/%Y')}"
        })

    jours_noms = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"]
    
    for salle in salles_to_display:
        emplois_salle = emplois_qs.filter(salle=salle)
        
        emplois_par_periode = defaultdict(lambda: {
            'horaires': set(),
            'grille': defaultdict(lambda: defaultdict(lambda: None)),
            'date_debut': None,
        })

        for emploi in emplois_salle:
            periode_key = f"Semestre {emploi.semestre} | {emploi.date_debut.strftime('%d/%m/%Y')} - {emploi.date_fin.strftime('%d/%m/%Y')}"
            
            horaire_formate = formater_horaire_affichage(emploi.horaire)
            
            if not emplois_par_periode[periode_key]['date_debut'] or emploi.date_debut > emplois_par_periode[periode_key]['date_debut']:
                emplois_par_periode[periode_key]['date_debut'] = emploi.date_debut

            emplois_par_periode[periode_key]['horaires'].add(horaire_formate)
            emplois_par_periode[periode_key]['grille'][horaire_formate][emploi.jour_index] = emploi

        latest_periode = None
        if emplois_par_periode:
            latest_periode = max(
                emplois_par_periode.items(),
                key=lambda x: x[1]['date_debut']
            )[0]

        salle.emplois_par_periode = {}
        for periode, data in emplois_par_periode.items():
            def convertir_horaire_en_minutes(horaire_str):
                try:
                    debut_str = horaire_str.split(' - ')[0].strip()
                    if 'h' in debut_str:
                        if 'h30' in debut_str:
                            heures = int(debut_str.split('h')[0])
                            minutes = 30
                        else:
                            heures = int(debut_str.split('h')[0])
                            minutes = 0
                    else:
                        heures = int(debut_str)
                        minutes = 0
                    return heures * 60 + minutes
                except (ValueError, IndexError):
                    return 0
            
            sorted_horaires = sorted(
                list(data['horaires']), 
                key=convertir_horaire_en_minutes
            )
            
            table_rows = []
            for horaire in sorted_horaires:
                row = {'horaire': horaire, 'jours': []}
                for jour_index in range(7):
                    emploi = data['grille'][horaire].get(jour_index)
                    row['jours'].append(emploi)
                table_rows.append(row)

            salle.emplois_par_periode[periode] = {
                'table': table_rows,
                'latest_only': (periode == latest_periode)
            }

    total_emplois = emplois_qs.count()
    
    context = {
        'user': request.user,
        'salles': salles_to_display,
        'all_salles': all_salles_for_filter,
        'student_filiere': student_filiere,
        'selected_salle_id': int(salle_id) if salle_id else None,
        'total_salles': all_salles_for_filter.count(),
        'total_emplois': total_emplois,
        'salles_occupees': salles_to_display.count(),
        'jours': range(7),
        'jours_noms': jours_noms,
        'is_student_view': True,
        'student_periodes_disponibles': student_periodes_disponibles,
    }
    
    return render(request, 'etudiantpage/emplois.html', context)
@student_required
@login_required
def export_pdf_emploi_temps_etudiant(request):
    """
    Fonction pour exporter l'emploi du temps de l'étudiant en PDF
    avec le design de l'export admin.
    """
    if not request.user.filiere:
        return HttpResponse("Vous n'êtes pas associé à une filière.", status=400)

    student_filiere = request.user.filiere
    date_debut_str = request.GET.get('date_debut')
    date_fin_str = request.GET.get('date_fin')

    emplois_qs = Emplois.objects.select_related(
        'enseignement', 'filiere', 'salle', 'enseignement__ue'
    ).prefetch_related(
        'enseignement__enseignant_responsable'
    ).filter(filiere=student_filiere).order_by('salle__nom', 'date_debut', 'jour_index', 'horaire').distinct()

    if date_debut_str and date_fin_str:
        try:
            date_debut = datetime.strptime(date_debut_str, '%Y-%m-%d').date()
            date_fin = datetime.strptime(date_fin_str, '%Y-%m-%d').date()
            emplois_qs = emplois_qs.filter(date_debut__lte=date_fin, date_fin__gte=date_debut)
        except ValueError:
            pass
    else:
        derniere_periode = emplois_qs.order_by('-date_fin').first()
        if derniere_periode:
            emplois_qs = emplois_qs.filter(
                date_debut=derniere_periode.date_debut,
                date_fin=derniere_periode.date_fin
            )

    emplois_par_salle = defaultdict(list)
    for emploi in emplois_qs:
        emplois_par_salle[emploi.salle].append(emploi)

    if not emplois_par_salle:
        return HttpResponse("Aucun emploi du temps disponible pour votre filière.", status=404)

    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="emploi_du_temps_{student_filiere.nom.replace(" ", "_")}.pdf"'
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=20, leftMargin=20, topMargin=20, bottomMargin=20)

    styles = getSampleStyleSheet()
    centered_style = ParagraphStyle('CenteredStyle', parent=styles['Normal'], fontSize=7, alignment=TA_CENTER, fontName='Helvetica', leading=9)
    horaire_style = ParagraphStyle('HoraireStyle', parent=styles['Normal'], fontSize=8, alignment=TA_CENTER, fontName='Helvetica-Bold', leading=10)
    header_left_style = ParagraphStyle('HeaderLeftStyle', parent=styles['Normal'], fontSize=8, alignment=TA_CENTER, spaceAfter=0, fontName='Helvetica')
    header_right_style = ParagraphStyle('HeaderRightStyle', parent=styles['Normal'], fontSize=8, alignment=TA_CENTER, spaceAfter=0, fontName='Helvetica')
    subheader_style = ParagraphStyle('SubHeaderStyle', parent=styles['Normal'], fontSize=10, alignment=TA_CENTER, spaceAfter=3, fontName='Helvetica')
    title_style = ParagraphStyle('TitleStyle', parent=styles['Heading1'], fontSize=14, alignment=TA_CENTER, spaceAfter=10, fontName='Helvetica-Bold', textColor=colors.HexColor('#000000'), backColor=colors.HexColor('#A9D0F5'))
    room_style = ParagraphStyle('RoomStyle', parent=styles['Heading2'], fontSize=13, alignment=TA_CENTER, spaceAfter=10, spaceBefore=15, fontName='Helvetica-Bold')
    periode_style = ParagraphStyle('PeriodeStyle', parent=styles['Normal'], fontSize=11, alignment=TA_CENTER, spaceAfter=8, fontName='Helvetica-Oblique')

    def create_header():
        header_story = []
        logo = None
        try:
            logo_path = finders.find('img/logo.png')
            if logo_path:
                logo = Image(logo_path, width=125, height=40)
                logo.hAlign = 'CENTER'
                logo.keepAspectRatio = True
        except Exception as e:
            print(f"Erreur chargement logo: {e}")

        header_data = [
            [Paragraph("RÉPUBLIQUE DU CAMEROUN<br/>PAIX – TRAVAIL – PATRIE", header_left_style), logo or Spacer(1,1), Paragraph("REPUBLIC OF CAMEROON<br/>PEACE – WORK – FATHERLAND", header_right_style)],
            [Paragraph("Université de Douala<br/>Faculté des Sciences", header_left_style), "", Paragraph("The University of Douala<br/>Faculty of Science", header_right_style)]
        ]
        header_table = Table(header_data, colWidths=[2.5*inch, 1.5*inch, 2.5*inch])
        header_table.setStyle(TableStyle([
            ('ALIGN', (0,0), (0,-1), 'LEFT'), ('ALIGN', (1,0), (1,-1), 'CENTER'), ('ALIGN', (2,0), (2,-1), 'RIGHT'),
            ('VALIGN', (0,0), (-1,-1), 'TOP'), ('LEFTPADDING', (0,0), (-1,-1), 0), ('RIGHTPADDING', (0,0), (-1,-1), 0),
        ]))
        header_story.append(header_table)
        header_story.append(Spacer(1, 10))
        header_story.append(Paragraph("Division de la Programmation et du Suivi des Activités Académiques", subheader_style))
        header_story.append(Paragraph("Division of Programming and Academic Activities Follow-up", subheader_style))
        header_story.append(Spacer(1, 10))
        
        title_text = f"EMPLOI DU TEMPS - {student_filiere.nom} ({student_filiere.niveau})"
        if date_debut_str and date_fin_str:
            title_text += f"<br/>Période: {date_debut_str} au {date_fin_str}"
            
        header_story.append(Paragraph(title_text, title_style))
        header_story.append(Spacer(1, 20))
        return header_story

    def create_footer():
        footer_story = []
        footer_story.append(Spacer(1, 30))
        current_date = date.today().strftime("%d %B %Y").upper()
        footer_table_data = [
            [Paragraph("<i>NB : Pour toute sollicitation, bien vouloir se rapprocher du secrétariat du VDP.</i>", styles['Normal']), Paragraph(f"DOYEN<br/><br/><br/>{current_date}", styles['Normal'])]
        ]
        footer_table = Table(footer_table_data, colWidths=[4*inch, 2.5*inch])
        footer_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (0, 0), 'LEFT'), ('ALIGN', (1, 0), (1, 0), 'RIGHT'), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ]))
        footer_story.append(footer_table)
        return footer_story

    story = []
    jours = ['Lundi', 'Mardi', 'Mercredi', 'Jeudi', 'Vendredi', 'Samedi', 'Dimanche']
    sorted_salles = sorted(emplois_par_salle.keys(), key=lambda s: s.nom)

    for i, salle in enumerate(sorted_salles):
        story.extend(create_header())
        story.append(Paragraph(f"Salle : {salle.nom} (Campus: {salle.campus.nom if salle.campus else 'N/A'}) ({salle.campus.localisation if salle.campus else 'N/A'})", room_style))
        
        emplois_de_la_salle = emplois_par_salle[salle]
        emplois_grouped_by_periode = defaultdict(list)
        for emploi in emplois_de_la_salle:
            key = f'Semestre {emploi.semestre} | {emploi.date_debut.strftime("%d/%m/%Y")} au {emploi.date_fin.strftime("%d/%m/%Y")}'
            emplois_grouped_by_periode[key].append(emploi)

        for periode, emplois_periode in emplois_grouped_by_periode.items():
            story.append(Paragraph(f"Période : {periode}", periode_style))
            horaires = sorted(list(set(e.horaire for e in emplois_periode)))
            table_data = [['Horaires'] + jours]

            for horaire in horaires:
                row = [Paragraph(horaire, horaire_style)]
                for jour_index in range(7):
                    emploi_trouve = next((e for e in emplois_periode if e.horaire == horaire and e.jour_index == jour_index), None)
                    if emploi_trouve and emploi_trouve.enseignement:
                        cell_content = []
                        ue_code = emploi_trouve.enseignement.ue.code if emploi_trouve.enseignement.ue else 'N/A'
                        cell_content.append(f"<b>{ue_code}</b>")
                        if emploi_trouve.enseignement.ue.options:
                            cell_content.append(f"<font size='6'>{emploi_trouve.enseignement.ue.options}</font>")
                        
                        enseignants_list = [f"{ens.last_name} {ens.first_name}" for ens in emploi_trouve.enseignement.enseignant_responsable.all()]
                        enseignants_str = " | ".join(enseignants_list) if enseignants_list else "N/A"
                        cell_content.append(f"<font size='6'>{enseignants_str}</font>")

                        row.append(Paragraph('<br/>'.join(cell_content), centered_style))
                    else:
                        row.append(Paragraph('', centered_style))
                table_data.append(row)

            table = Table(table_data, colWidths=[1.2*inch] + [0.9*inch]*7)
            table.setStyle(TableStyle([
                ('ALIGN', (0,0), (-1,0), 'CENTER'), ('VALIGN', (0,0), (-1,0), 'MIDDLE'), ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'), ('FONTSIZE', (0,0), (-1,0), 10),
                ('ALIGN', (0,1), (0,-1), 'CENTER'), ('VALIGN', (0,1), (0,-1), 'MIDDLE'), ('FONTNAME', (0,1), (0,-1), 'Helvetica-Bold'), ('FONTSIZE', (0,1), (0,-1), 8),
                ('ALIGN', (1,1), (-1,-1), 'CENTER'), ('VALIGN', (1,1), (-1,-1), 'MIDDLE'), ('FONTSIZE', (1,1), (-1,-1), 7),
                ('GRID', (0,0), (-1,-1), 1, colors.black),
                ('LEFTPADDING', (0,0), (-1,-1), 3), ('RIGHTPADDING', (0,0), (-1,-1), 3), ('TOPPADDING', (0,0), (-1,-1), 3), ('BOTTOMPADDING', (0,0), (-1,-1), 3),
            ]))
            story.append(table)
            story.append(Spacer(1, 15))

        story.extend(create_footer())
        if i < len(sorted_salles) - 1:
            story.append(PageBreak())

    doc.build(story)
    pdf = buffer.getvalue()
    buffer.close()
    response.write(pdf)
    return response


# Vue Django pour utiliser la fonction d'exportation des étudiants
@student_required
@require_http_methods(["GET"])
def exporter_emploi_temps_pdf(request):
    """
    Vue Django pour générer le PDF de l'emploi du temps étudiant
    Version conforme aux standards de la Faculté des Sciences
    """
    try:
        return export_pdf_emploi_temps_etudiant(request)
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Erreur lors de la génération du PDF de l'emploi du temps étudiant: {str(e)}")
        
        return HttpResponse(
            f"Erreur lors de la génération du PDF: {str(e)}", 
            status=500,
            content_type='text/plain; charset=utf-8'
        )