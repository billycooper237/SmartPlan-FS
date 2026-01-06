from django.shortcuts import render, redirect
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from accounts.models import Incident, Filiere, User
from django.utils import timezone
from reservation.models import Reservation
from theme.decorateur import admin_required, teacher_required, student_required
from django.shortcuts import render, redirect, get_object_or_404
from django.db.models import Q, Count
from datetime import datetime, timedelta
from django.shortcuts import render, redirect
from django.contrib import messages
from django.db import models
from django.utils import timezone
from datetime import datetime, time
from reservation.models import Reservation, Salle, Materiel
from emploi_du_temps.models import Enseignement
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.core.exceptions import ValidationError

#
# ================================= Gestion des incidents  ==============================
#                                                                                       #
# ============================ gestion des incidents ===================================

# =================== ENSEIGNANT ======================== # 
@teacher_required
@login_required
def signaler_incident(request):
    # Récupérer les statistiques pour les cartes
    mes_incidents = Incident.objects.filter(user=request.user).count()
    incidents_resolus = Incident.objects.filter(user=request.user).count()  # À adapter selon votre logique de résolution
    
    context = {
        'mes_incidents': mes_incidents,
        'incidents_resolus': incidents_resolus,
    }
    
    return render(request, 'enseignantpage/incident/incident.html', context)
@teacher_required
@login_required
def enregistrer_incident(request):
    if request.method == 'POST':
        motif = request.POST.get('motif')
        description = request.POST.get('description')
        date_incident = request.POST.get('date')
        
        # Validation des données
        if not motif or not description or not date_incident:
            messages.error(request, "Veuillez remplir tous les champs obligatoires.")
            return redirect('reservation:signaler_incident')
        
        try:
            # Créer et enregistrer l'incident
            incident = Incident(
                user=request.user,
                motif=motif,
                description=description,
                date=date_incident
            )
            incident.save()
            
            messages.success(request, "Votre incident a été signalé avec succès.")
            return redirect('reservation:signaler_incident')
            
        except Exception as e:
            messages.error(request, f"Une erreur s'est produite: {str(e)}")
            return redirect('reservation:signaler_incident')
    
    return redirect('reservation:signaler_incident')

# ==================== Administrateur ======================= #
@admin_required
@login_required
def gestion_incidents(request):
    # Récupérer tous les incidents avec les informations utilisateur
    incidents = Incident.objects.select_related('user').all().order_by('-created_at')
    
    # Statistiques
    total_incidents = incidents.count()
    
    # Calculer les incidents du mois en cours
    debut_mois = timezone.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    incidents_ce_mois = Incident.objects.filter(
        created_at__gte=debut_mois
    ).count()
    
    # Recherche
    search_query = ''
    if request.method == 'POST' and 'search' in request.POST:
        search_query = request.POST.get('query', '')
        if search_query:
            incidents = incidents.filter(
                Q(user__first_name__icontains=search_query) |
                Q(user__last_name__icontains=search_query) |
                Q(user__email__icontains=search_query) |
                Q(motif__icontains=search_query) |
                Q(user__role__icontains=search_query)
            )
    
    # Suppression d'un incident
    if request.method == 'POST' and 'delete' in request.POST:
        incident_id = request.POST.get('id')
        try:
            incident = Incident.objects.get(id=incident_id)
            incident.delete()
            messages.success(request, "L'incident a été supprimé avec succès.")
        except Incident.DoesNotExist:
            messages.error(request, "L'incident spécifié n'existe pas.")
        return redirect('reservation:gerer_incident')
    
    context = {
        'incidents': incidents,
        'total_incidents': total_incidents,
        'incidents_ce_mois': incidents_ce_mois,
        'search_query': search_query,
    }
    
    return render(request, 'administrateur/incident/incident.html', context)


# =================== ETUDIANT ======================== #

@student_required
@login_required
def signaler_incident_etudiant(request):
    # Récupérer les statistiques pour les cartes
    mes_incidents = Incident.objects.filter(user=request.user).count()
    incidents_resolus = Incident.objects.filter(user=request.user).count()  # À adapter selon votre logique de résolution
    
    context = {
        'mes_incidents': mes_incidents,
        'incidents_resolus': incidents_resolus,
    }
    
    return render(request, 'etudiantpage/incident/incident.html', context)

@student_required
@login_required
def enregistrer_incident_etudiant(request):
    if request.method == 'POST':
        motif = request.POST.get('motif')
        description = request.POST.get('description')
        date_incident = request.POST.get('date')
        
        # Validation des données
        if not motif or not description or not date_incident:
            messages.error(request, "Veuillez remplir tous les champs obligatoires.")
            return redirect('reservation:signaler_incident_etudiant')
        
        try:
            # Créer et enregistrer l'incident
            incident = Incident(
                user=request.user,
                motif=motif,
                description=description,
                date=date_incident
            )
            incident.save()
            
            messages.success(request, "Votre incident a été signalé avec succès.")
            return redirect('reservation:signaler_incident_etudiant')
            
        except Exception as e:
            messages.error(request, f"Une erreur s'est produite: {str(e)}")
            return redirect('reservation:signaler_incident_etudiant')
    
    return redirect('reservation:signaler_incident_etudiant')

# ============================ gestion des reservations ===================================

# ++++++++++++++++++++++++++++ reservation enseignant +++++++++++++++++++++++++++

@teacher_required
@login_required
def creer_reservations(request):
    enseignements_list = Enseignement.objects.prefetch_related(
        'ue', 'enseignant_responsable'
    ).filter(enseignant_responsable=request.user)

    reservations_list = Reservation.objects.filter(
        enseignant=request.user
    ).order_by('-date_creation')

    salles_disponibles = Salle.objects.filter(statut='Disponible')
    materiels_disponibles = Materiel.objects.filter(statut='Disponible')

    # Calcul des statistiques pour les cartes
    reservations_confirmees = reservations_list.filter(statut=True).count()
    reservations_attente = reservations_list.filter(statut=False, confirmation_date__isnull=True).count()
    reservations_refusees = reservations_list.filter(statut=False).exclude(confirmation_date__isnull=True).count()

    if request.method == 'POST':
        if 'create' in request.POST:
            try:
                enseignement_id = request.POST.get('enseignement')
                if not enseignement_id:
                    messages.error(request, "Veuillez sélectionner un enseignement.")
                    return redirect('reservation:creer_reservations')
                
                enseignement = get_object_or_404(
                    Enseignement, id=enseignement_id,
                    enseignant_responsable=request.user
                )
                
                # Validation des données obligatoires
                date_reservation = request.POST.get('date_reservation')
                heure_debut = request.POST.get('heure_debut')
                heure_fin = request.POST.get('heure_fin')
                
                if not all([date_reservation, heure_debut, heure_fin]):
                    messages.error(request, "Veuillez remplir tous les champs obligatoires.")
                    return redirect('reservation:creer_reservations')
                
                # Vérification des conflits de réservation
                conflits = Reservation.objects.filter(
                    Q(salle=request.POST.get('salle')) | Q(enseignant=request.user),
                    date_reservation=date_reservation
                ).filter(
                    Q(heure_debut__lt=heure_fin, heure_fin__gt=heure_debut) |
                    Q(heure_debut__gte=heure_debut, heure_debut__lt=heure_fin) |
                    Q(heure_fin__gt=heure_debut, heure_fin__lte=heure_fin)
                )
                
                if conflits.exists():
                    messages.error(request, "Conflit de réservation détecté. Veuillez choisir un autre créneau.")
                    return redirect('reservation:creer_reservations')
                
                # Création de la réservation
                salle_id = request.POST.get('salle')
                salle = Salle.objects.filter(id=salle_id, statut='Disponible').first() if salle_id else None
                
                reservation = Reservation(
                    cours=enseignement.ue,
                    enseignant=request.user,
                    salle=salle,
                    date_reservation=date_reservation,
                    heure_debut=heure_debut,
                    heure_fin=heure_fin,
                    motif=request.POST.get('motif', ''),
                    created_by=request.user,
                    statut=False,  # En attente
                )
                reservation.save() # Save to get an ID

                # Ajout des matériels
                materiels_ids = request.POST.getlist('materiels')
                if materiels_ids:
                    materiels = Materiel.objects.filter(id__in=materiels_ids, statut='Disponible')
                    reservation.materiels_reserves.set(materiels)

                # Update type_reservation and save again
                if reservation.salle and reservation.materiels_reserves.exists():
                    reservation.type_reservation = Reservation.TypeReservation.SALLE_ET_MATERIEL
                elif reservation.salle:
                    reservation.type_reservation = Reservation.TypeReservation.SALLE
                else:
                    reservation.type_reservation = Reservation.TypeReservation.MATERIEL
                reservation.save()

                messages.success(request, 'Réservation créée avec succès (en attente de validation).')
                return redirect('reservation:creer_reservations')

            except Exception as e:
                messages.error(request, f"Erreur lors de la création: {str(e)}")

        elif 'update' in request.POST:
            try:
                reservation_id = request.POST.get('id')
                if not reservation_id:
                    messages.error(request, "ID de réservation manquant.")
                    return redirect('reservation:creer_reservations')
                
                reservation = get_object_or_404(
                    Reservation, id=reservation_id, enseignant=request.user
                )

                # Mise à jour de l'enseignement
                enseignement_id = request.POST.get('enseignement')
                if enseignement_id:
                    enseignement = get_object_or_404(
                        Enseignement, id=enseignement_id,
                        enseignant_responsable=request.user
                    )
                    reservation.cours = enseignement.ue

                # Mise à jour des autres champs
                reservation.date_reservation = request.POST.get('date_reservation')
                reservation.heure_debut = request.POST.get('heure_debut')
                reservation.heure_fin = request.POST.get('heure_fin')
                reservation.motif = request.POST.get('motif', '')

                # Mise à jour de la salle
                salle_id = request.POST.get('salle')
                if salle_id:
                    reservation.salle = Salle.objects.filter(
                        id=salle_id, statut='Disponible'
                    ).first()
                else:
                    reservation.salle = None

                # Mise à jour des matériels
                materiels_ids = request.POST.getlist('materiels')
                if materiels_ids:
                    materiels = Materiel.objects.filter(id__in=materiels_ids, statut='Disponible')
                    reservation.materiels_reserves.set(materiels)
                else:
                    reservation.materiels_reserves.clear()

                # Réinitialisation du statut après modification
                reservation.statut = False
                reservation.confirmed_by = None
                reservation.confirmation_date = None
                reservation.save()

                messages.success(request, 'Réservation mise à jour (à valider de nouveau).')
                return redirect('reservation:creer_reservations')

            except Exception as e:
                messages.error(request, f"Erreur lors de la mise à jour: {str(e)}")

        elif 'delete' in request.POST:
            try:
                reservation_id = request.POST.get('id')
                if not reservation_id:
                    messages.error(request, "ID de réservation manquant.")
                    return redirect('reservation:creer_reservations')
                
                reservation = get_object_or_404(
                    Reservation, id=reservation_id, enseignant=request.user
                )
                reservation.delete()
                messages.success(request, 'Réservation supprimée avec succès.')
                return redirect('reservation:creer_reservations')
            except Exception as e:
                messages.error(request, f"Erreur lors de la suppression: {str(e)}")

    context = {
        'reservations': reservations_list,
        'enseignements': enseignements_list,
        'salles_disponibles': salles_disponibles,
        'materiels_disponibles': materiels_disponibles,
        'reservations_confirmees': reservations_confirmees,
        'reservations_attente': reservations_attente,
        'reservations_refusees': reservations_refusees,
    }
    return render(request, 'enseignantpage/reservation/visualiser_reservation.html', context)  


# +++++++++++++++++++++++++++++++++++++ reservation administrateur +++++++++++++++++++++++++++++
@admin_required
@login_required
def admin_gestion_reservations(request):
    # Récupérer toutes les réservations en attente et les organiser par date de création
    reservations_list = Reservation.objects.all().order_by('-date_creation')
    
    # Filtrer les réservations par statut pour les statistiques
    reservations_confirmees = reservations_list.filter(statut=True).count()
    reservations_attente = reservations_list.filter(statut=False, confirmation_date__isnull=True).count()
    reservations_refusees = reservations_list.filter(statut=False).exclude(confirmation_date__isnull=True).count()

    if request.method == 'POST':
        if 'valider' in request.POST:
            try:
                reservation_id = request.POST.get('id')
                if not reservation_id:
                    messages.error(request, "ID de réservation manquant.")
                    return redirect('reservation:admin_gestion_reservations')
                
                reservation = get_object_or_404(Reservation, id=reservation_id)
                
                # Validation de la réservation
                reservation.statut = True
                reservation.confirmed_by = request.user
                reservation.confirmation_date = timezone.now()
                reservation.save()
                
                messages.success(request, 'Réservation validée avec succès.')
                return redirect('reservation:admin_gestion_reservations')

            except Exception as e:
                messages.error(request, f"Erreur lors de la validation: {str(e)}")

        elif 'refuser' in request.POST:
            try:
                reservation_id = request.POST.get('id')
                if not reservation_id:
                    messages.error(request, "ID de réservation manquant.")
                    return redirect('reservation:admin_gestion_reservations')
                
                reservation = get_object_or_404(Reservation, id=reservation_id)
                
                # Refus de la réservation
                reservation.statut = False
                reservation.confirmed_by = request.user
                reservation.confirmation_date = timezone.now()
                reservation.save()
                
                messages.success(request, 'Réservation refusée avec succès.')
                return redirect('reservation:admin_gestion_reservations')

            except Exception as e:
                messages.error(request, f"Erreur lors du refus: {str(e)}")

        elif 'supprimer' in request.POST:
            try:
                reservation_id = request.POST.get('id')
                if not reservation_id:
                    messages.error(request, "ID de réservation manquant.")
                    return redirect('reservation:admin_gestion_reservations')
                
                reservation = get_object_or_404(Reservation, id=reservation_id)
                reservation.delete()
                
                messages.success(request, 'Réservation supprimée avec succès.')
                return redirect('reservation:admin_gestion_reservations')
                
            except Exception as e:
                messages.error(request, f"Erreur lors de la suppression: {str(e)}")

    # Préparer le contexte pour le template
    context = {
        'reservations': reservations_list,
        'reservations_confirmees': reservations_confirmees,
        'reservations_attente': reservations_attente,
        'reservations_refusees': reservations_refusees,
    }
    
    return render(request, 'administrateur/reservation/reservation.html', context)

# ================================= gestion des profis =====================================
@student_required
@login_required
def modifier_profil(request):
    user = request.user

    if request.method == 'POST':
        # Récupération sécurisée avec valeurs par défaut
        user.last_name = request.POST.get('last_name', user.last_name)
        user.first_name = request.POST.get('first_name', user.first_name)
        user.matricule = request.POST.get('matricule', user.matricule)
        user.email = request.POST.get('email', user.email)
        user.sexe = request.POST.get('sexe', user.sexe)

        # Gestion de la photo
        if 'photo' in request.FILES:
            # Supprimer l'ancienne photo si elle existe
            if user.photo:
                user.photo.delete(save=False)
            user.photo = request.FILES['photo']

        # Gestion de la filière
        filiere_id = request.POST.get('filiere')
        if filiere_id:
            try:
                filiere = Filiere.objects.get(id=filiere_id)
                user.filiere = filiere
            except Filiere.DoesNotExist:
                messages.warning(request, "La filière sélectionnée n'existe pas.")
        else:
            user.filiere = None

        # Validation des données
        try:
            user.full_clean()  # Validation du modèle
            user.save()
            messages.success(request, '✅ Profil mis à jour avec succès !')
            return redirect('theme:page_etudiant')
        except ValidationError as e:
            for field, errors in e.message_dict.items():
                for error in errors:
                    messages.error(request, f"Erreur {field}: {error}")
            return redirect('theme:page_etudiant')


    # Si GET, on prépare les données pour le formulaire
    filieres = Filiere.objects.all().order_by('nom', 'niveau')
    return render(request, 'etudiantpage/partials/topbar.html', {'filieres': filieres})


@teacher_required
@login_required
def modifier_profil_enseignant(request):
    user = request.user

    # Vérifier que l'utilisateur est bien un enseignant
    if user.role != User.Role.enseignant:
        messages.error(request, "Accès réservé aux enseignants.")
        return redirect('theme:page_enseignant')

    if request.method == 'POST':
        # Récupération sécurisée avec valeurs par défaut
        user.last_name = request.POST.get('last_name', user.last_name)
        user.first_name = request.POST.get('first_name', user.first_name)
        user.email = request.POST.get('email', user.email)
        user.sexe = request.POST.get('sexe', user.sexe)
        user.specialite = request.POST.get('specialite', user.specialite)
        
        # Gestion de la disponibilité
        user.disponible = 'disponible' in request.POST
        
        # Gestion de la photo
        if 'photo' in request.FILES:
            # Supprimer l'ancienne photo si elle existe
            if user.photo:
                user.photo.delete(save=False)
            user.photo = request.FILES['photo']

        # Validation des données
        try:
            user.full_clean()
            user.save()
            messages.success(request, '✅ Profil enseignant mis à jour avec succès !')
            return redirect('theme:page_enseignant')
            
        except ValidationError as e:
            for field, errors in e.message_dict.items():
                for error in errors:
                    messages.error(request, f"Erreur {field}: {error}")
            return redirect('theme:page_enseignant')

    # Si GET, on affiche le formulaire
    return render(request, 'enseignantpage/partials/topbar.html')

# Décorateur personnalisé pour les enseignants
def enseignant_required(view_func):
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('accounts:login')
        if request.user.role != User.Role.enseignant:
            messages.error(request, "Accès réservé aux enseignants.")
            return redirect('theme:page_etudiant')
        return view_func(request, *args, **kwargs)
    return wrapper

@admin_required
@login_required
def modifier_profil_administrateur(request):
    user = request.user

    # Vérifier que l'utilisateur est bien un administrateur
    if user.role != User.Role.administrateur:
        messages.error(request, "Accès réservé aux administrateurs.")
        return redirect('theme:page_admin')

    if request.method == 'POST':
        # Récupération sécurisée avec valeurs par défaut
        user.last_name = request.POST.get('last_name', user.last_name)
        user.first_name = request.POST.get('first_name', user.first_name)
        user.email = request.POST.get('email', user.email)
        user.sexe = request.POST.get('sexe', user.sexe)

        # Gestion de la photo
        if 'photo' in request.FILES:
            # Supprimer l'ancienne photo si elle existe
            if user.photo:
                user.photo.delete(save=False)
            user.photo = request.FILES['photo']

        # Validation des données
        try:
            user.full_clean()
            user.save()
            messages.success(request, '✅ Profil administrateur mis à jour avec succès !')
            return redirect('theme:page_admin')
            
        except ValidationError as e:
            for field, errors in e.message_dict.items():
                for error in errors:
                    messages.error(request, f"Erreur {field}: {error}")
            return redirect('theme:page_admin')

    # Si GET, on affiche le formulaire
    return render(request, 'administrateur/partials/topbar.html')

# Décorateur personnalisé pour les administrateurs
def administrateur_required(view_func):
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('accounts:login')
        if request.user.role != User.Role.administrateur:
            messages.error(request, "Accès réservé aux administrateurs.")
            return redirect('theme:acceuil')
        return view_func(request, *args, **kwargs)
    return wrapper

def abscence_enseignant(request):
    return render(request, 'etudiantpage/absence_enseignant.html')


# views.py
from django.shortcuts import render

def handler403(request, exception=None):
    """Vue personnalisée pour les erreurs 403"""
    context = {
        'error_message': 'Accès refusé',
        'detail_message': 'Vous n\'avez pas la permission d\'accéder à cette page.'
    }
    return render(request, '403.html', context, status=403)

def custom_permission_denied(request, exception=None):
    """Vue pour permission denied avec expiration de session"""
    if not request.user.is_authenticated:
        # Rediriger vers login si session expirée
        from django.shortcuts import redirect
        from django.urls import reverse
        return redirect(reverse('accounts:login') + '?session_expired=true')
    
    return handler403(request, exception)

def handler404(request, exception):
    """Vue personnalisée pour les erreurs 404"""
    return render(request, '404.html', status=404)

def handler500(request):
    """Vue personnalisée pour les erreurs 500"""
    return render(request, '500.html', status=500)