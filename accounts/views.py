import secrets
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login
from django.contrib import messages
from django.urls import reverse
from django.http import HttpResponse, JsonResponse
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from .forms import SignUpForm, LoginForm, AdminSignUpForm, UserRoleChangeForm ,BulkEmailForm
from .models import User ,EmailLog , Indisponibilite , JourFerie
from django.contrib.auth.decorators import user_passes_test, login_required
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.cache import never_cache
from django.contrib.auth import logout as auth_logout
from theme.decorateur import admin_required, teacher_required, student_required
from django.contrib.auth.forms import PasswordChangeForm
from emploi_du_temps.models import  Emplois, Enseignement
from reservation.models import Reservation
from django.core.mail import EmailMessage
from django.db import transaction, IntegrityError
from django.conf import settings
from django.core.paginator import Paginator
from django.contrib import messages
from django.utils import timezone
from datetime import timedelta
from django.contrib.auth.views import PasswordResetView, PasswordResetDoneView, PasswordResetConfirmView, PasswordResetCompleteView
from django.http import JsonResponse
from django.contrib.auth.forms import PasswordResetForm
from django.template.loader import render_to_string
from django.utils.http import urlsafe_base64_encode
from django.utils.encoding import force_bytes
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.conf import settings

def register(request):
    if request.method == 'POST':
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = form.save()
            login_url = reverse('accounts:login')
            messages.success(request, 'Connexion réussie.')

            if request.headers.get('HX-Request'):
                response = HttpResponse()
                response['HX-Redirect'] = login_url
                return response
            return redirect(login_url)
        else:
            if request.headers.get('HX-Request'):
                return render(request, 'accounts/_register_form.html', {'form': form})
    else:
        form = SignUpForm()
    
    return render(request, 'accounts/register.html', {'form': form})

def validate_email_view(request):
    email = request.GET.get('email', '')
    try:
        validate_email(email)
        if User.objects.filter(email=email).exists():
            return JsonResponse({
                'valid': False,
                'message': 'Email déjà utilisé',
                'html': '<span class="text-red-600">⚠ Email déjà utilisé</span>'
            }, status=400)
        return JsonResponse({
            'valid': True,
            'message': 'Email valide',
            'html': '<span class="text-green-600">✓ Email valide</span>'
        })
    except ValidationError:
        return JsonResponse({
            'valid': False,
            'message': 'Format email invalide',
            'html': '<span class="text-red-600">⚠ Format email invalide</span>'
        }, status=400)
@csrf_exempt
@never_cache
def login_view(request):
    # Si déjà connecté, rediriger selon le rôle
    if request.user.is_authenticated:
        if request.user.is_admin_user:
            return redirect('theme:page_admin')
        elif request.user.is_teacher_user:
            return redirect('theme:page_enseignant')
        elif request.user.is_student_user:
            return redirect('theme:page_etudiant')
        else:
            return redirect('/')

    if request.method == 'POST':
        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)

            # **CRÉATION EXPLICITE DU TOKEN APRÈS LE LOGIN**
            tab_token = secrets.token_urlsafe(32)
            request.session['tab_token'] = tab_token
            request.session.modified = True  # Important !

            # Role-based redirection and messaging
            role_actions = {
                User.Role.administrateur: {
                    'redirect': 'theme:page_admin',
                    'message': f"Bienvenue administrateur {user.get_full_name()}"
                },
                User.Role.enseignant: {
                    'redirect': 'theme:page_enseignant'
                },
                User.Role.etudiant: {
                    'redirect': 'theme:page_etudiant'
                }
            }

            action = role_actions.get(user.role)

            if action:
                if 'message' in action:
                    messages.success(request, action['message'])
                
                # Créer la réponse de redirection avec le cookie
                response = redirect(action['redirect'])
                
                # **AJOUTER LE COOKIE DU TOKEN**
                response.set_cookie(
                    'tab_token',
                    tab_token,
                    max_age=3600,  # 1 heure
                    httponly=True,
                    samesite='Strict',
                    secure=settings.SESSION_COOKIE_SECURE
                )
                
                return response
            else:
                return redirect('/')
        else:
            messages.error(request, 'Email ou mot de passe invalide. Veuillez réessayer.')
            return render(request, 'accounts/login.html', {'form': form})
    else:
        form = LoginForm()
    
    return render(request, 'accounts/login.html', {'form': form})

def logout(request):
    # Déconnexion standard Django
    auth_logout(request)
    
    
    # Rediriger vers la page de login avec message
    messages.info(request, "Vous avez été déconnecté avec succès.")
    return redirect('accounts:login')

@csrf_exempt
def clear_session_message(request):
    """Nettoyer les messages de session (appelé en AJAX)"""
    if 'login_required_message' in request.session:
        del request.session['login_required_message']
    return JsonResponse({'status': 'cleared'})

@csrf_exempt
@user_passes_test(lambda u: u.is_superuser or u.role == 'administrateur')
def manage_user_roles(request):
    ALL_USER_COLUMNS = {
        'email': 'Email',
        'first_name': 'Prénom',
        'last_name': 'Nom',
        'matricule': 'Matricule',
        'specialite': 'Spécialité',
        'role': 'Rôle',
        'filiere': 'Filière',
        'is_active': 'Actif',
        'date_joined': 'Date d\'inscription',
        'last_login': 'Dernière connexion',
    }

    default_columns = ['email', 'first_name', 'last_name', 'role']
    selected_columns_keys = request.GET.getlist('columns')
    
    if not selected_columns_keys:
        selected_columns_keys = default_columns
    
    # Ensure only valid columns are selected
    selected_columns_keys = [col for col in selected_columns_keys if col in ALL_USER_COLUMNS]

    # Add 'pk' to selected columns for form handling, if not already present
    if 'pk' not in selected_columns_keys:
        selected_columns_keys.append('pk')

    users = User.objects.all().exclude(pk=request.user.pk).only(*selected_columns_keys)
    
    if request.method == 'POST':
        user_id = request.POST.get('user_id')
        user_to_edit = get_object_or_404(User, pk=user_id)
        form = UserRoleChangeForm(request.POST, instance=user_to_edit)
        if form.is_valid():
            form.save()
            messages.success(request, f'Le rôle de {user_to_edit.email} a été mis à jour.')
            # Redirect back to the same page with selected columns
            query_string = '&'.join([f'columns={col}' for col in selected_columns_keys if col != 'pk'])
            return redirect(f'{reverse("accounts:manage_user_roles")}?{query_string}')
        else:
            messages.error(request, 'Erreur lors de la mise à jour du rôle.')
    
    user_forms = []
    for user in users:
        user_forms.append({'user': user, 'form': UserRoleChangeForm(instance=user)})

    # Prepare selected columns for template, including their display names
    selected_columns = {key: ALL_USER_COLUMNS[key] for key in selected_columns_keys if key != 'pk'}

    context = {
        'user_forms': user_forms,
        'all_user_columns': ALL_USER_COLUMNS,
        'selected_columns': selected_columns,
        'selected_columns_keys': selected_columns_keys, # Pass keys for checkbox checking
    }

    return render(request, 'accounts/manage_user_roles.html', context)

@login_required
def profile_view(request):
    return render(request, 'accounts/profile.html')


@login_required
def change_password(request):
    if request.method == 'POST':
        form = PasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)  # Important!

            # Role-based redirection and messaging
            role_actions = {
                User.Role.administrateur: {
                    'redirect': 'accounts:password_change',
                    'message': f"Administrateur {user.get_full_name()}, votre mot de passe a été modifié avec succès."
                },
                User.Role.enseignant: {
                    'redirect': 'accounts:password_change',
                    'message': f"Enseignant {user.get_full_name()}, votre mot de passe a été modifié avec succès."
                },
                User.Role.etudiant: {
                    'redirect': 'accounts:password_change',
                    'message': f"Étudiant {user.get_full_name()}, votre mot de passe a été modifié avec succès."
                }
            }
            
            action = role_actions.get(user.role)

            if action:
                messages.success(request, action['message'])
                return redirect(action['redirect'])
            else:
                messages.success(request, 'Votre mot de passe a été modifié avec succès !')
                return redirect('/')
        else:
            messages.error(request, 'Veuillez corriger les erreurs ci-dessous.')
    else:
        form = PasswordChangeForm(request.user)
    
    return render(request, 'accounts/change_password.html', {'form': form})

# ============================= gestion des roles ==========================================
@admin_required
@login_required
def gestion_utilisateurs(request):
    # Récupérer tous les utilisateurs (sauf superuser)
    utilisateurs = User.objects.filter(is_superuser=False).order_by('-updated_at')
    
    # Statistiques
    total_utilisateurs = utilisateurs.count()
    administrateurs = utilisateurs.filter(role=User.Role.administrateur).count()
    enseignants = utilisateurs.filter(role=User.Role.enseignant).count()
    etudiants = utilisateurs.filter(role=User.Role.etudiant).count()
    
    context = {
        'utilisateurs': utilisateurs,
        'total_utilisateurs': total_utilisateurs,
        'administrateurs': administrateurs,
        'enseignants': enseignants,
        'etudiants': etudiants,
    }
    return render(request, 'administrateur/roles/role.html', context)

@admin_required
@login_required
def changer_role_utilisateur(request, user_id):
    if request.method == 'POST':
        try:
            utilisateur = get_object_or_404(User, id=user_id, is_superuser=False)
            action = request.POST.get('action')
            
            if action == 'nommer':
                # Sauvegarder l'ancien rôle dans le champ 'ancien_role'
                utilisateur.ancien_role = utilisateur.role
                # Changer le rôle à administrateur
                utilisateur.role = User.Role.administrateur
                utilisateur.save()
                
                messages.success(request, f'{utilisateur.get_full_name()} a été nommé administrateur.')
                
            elif action == 'destituer':
                if not utilisateur.ancien_role:
                    error_msg = f"Impossible de destituer {utilisateur.get_full_name()}. L'ancien rôle est inconnu."
                    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
                        return JsonResponse({'success': False, 'error': error_msg})
                    messages.error(request, error_msg)
                    return redirect('accounts:gestion_utilisateurs')

                # Restaurer l'ancien rôle
                utilisateur.role = utilisateur.ancien_role
                utilisateur.ancien_role = None  # Effacer l'ancien rôle après restauration
                utilisateur.save()
                
                messages.success(request, f'{utilisateur.get_full_name()} a été destitué et son rôle ({utilisateur.get_role_display()}) a été restauré.')

            # Réponse AJAX pour mettre à jour l'interface utilisateur
            if request.headers.get('x-requested-with') == 'XMLHttpRequest':
                return JsonResponse({
                    'success': True,
                    'nouveau_role': utilisateur.get_role_display() if utilisateur.role else 'Aucun',
                    'role_value': utilisateur.role or '',
                    'matricule': utilisateur.matricule or '',
                    'filiere': utilisateur.filiere.nom if utilisateur.filiere else '',
                    'specialite': utilisateur.specialite or ''
                })
                
        except Exception as e:
            error_msg = f"Erreur lors de la modification du rôle : {str(e)}"
            if request.headers.get('x-requested-with') == 'XMLHttpRequest':
                return JsonResponse({'success': False, 'error': error_msg})
            messages.error(request, error_msg)
    
    return redirect('accounts:gestion_utilisateurs')

    # ================================== emplois admin-ancien enseignant ===================
    # views.py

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

@login_required
@admin_required
def emplois_admin_view(request):
    """
    Afficher les emplois du temps par salle pour un admin (ancien enseignant).
    Logique adaptée de la vue mes_emplois_temps_teacher.
    """
    try:
        # Get schedules for the current user (admin who was a teacher)
        emplois_qs = Emplois.objects.select_related(
            'enseignement', 'filiere', 'salle', 'salle__campus'
        ).prefetch_related(
            'enseignement__ue',
            'enseignement__enseignant_responsable'
        ).filter(
            enseignement__enseignant_responsable=request.user
        ).order_by('salle__nom', 'date', 'horaire').distinct()

        if not emplois_qs.exists():
            messages.info(request, "Vous n'avez aucun enseignement ou emploi du temps associé à votre compte.")
            return render(request, 'administrateur/emplois/mes_emplois.html', {'salles': []})

        # Handle filtering by room (salle)
        salle_id = request.GET.get('salle_id')
        if salle_id and salle_id != 'None':
            emplois_qs = emplois_qs.filter(salle__id=salle_id)

        # Get all rooms for the filter dropdown (only those with the user's schedules)
        salle_ids_with_user_emplois = Emplois.objects.filter(enseignement__enseignant_responsable=request.user).values_list('salle__id', flat=True).distinct()
        all_salles_for_filter = Salle.objects.filter(id__in=salle_ids_with_user_emplois).order_by('nom')
        
        # Get the salles that actually have schedules based on the (potentially filtered) queryset
        salle_ids_with_emplois = emplois_qs.values_list('salle__id', flat=True).distinct()
        salles_to_display = Salle.objects.filter(id__in=salle_ids_with_emplois).order_by('nom')

        # Get available periods for the user
        mes_periodes = Emplois.objects.filter(
            enseignement__enseignant_responsable=request.user
        ).values('date_debut', 'date_fin').distinct().order_by('-date_fin')
        
        mes_periodes_disponibles = []
        for periode in mes_periodes:
            mes_periodes_disponibles.append({
                'debut': periode['date_debut'],
                'fin': periode['date_fin'],
                'label': f"{periode['date_debut'].strftime('%d/%m/%Y')} au {periode['date_fin'].strftime('%d/%m/%Y')}"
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
                
                horaire_formate = formater_horaire_affichage(emploi.horaire)
                
                emplois_par_periode[periode_key]['horaires'].add(horaire_formate)
                emplois_par_periode[periode_key]['grille'][horaire_formate][emploi.jour_index] = emploi

            salle.emplois_par_periode = {}
            for periode, data in emplois_par_periode.items():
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
                # Sort periods to get the most recent one first
                sorted_periodes = sorted(salle.emplois_par_periode.items(), key=lambda item: datetime.strptime(item[0].split(' - ')[1], '%d/%m/%Y'), reverse=True)
                salle.emplois_par_periode = dict(sorted_periodes)
                salle.first_periode = sorted_periodes[0] if sorted_periodes else None
            except (IndexError, ValueError):
                 salle.first_periode = list(salle.emplois_par_periode.items())[0] if salle.emplois_par_periode else None


        # Statistics
        total_emplois_count = emplois_qs.count()
        salles_occupees_count = salles_to_display.count()

        context = {
            'user': request.user,
            'salles': salles_to_display,
            'all_salles': all_salles_for_filter,
            'selected_salle_id': int(salle_id) if salle_id and salle_id != 'None' else None,
            'jours_noms': jours_noms,
            'total_salles': all_salles_for_filter.count(),
            'salles_occupees': salles_occupees_count,
            'total_emplois': total_emplois_count,
            'emplois_enseignant': total_emplois_count,
            'mes_periodes_disponibles': mes_periodes_disponibles,
        }

        return render(request, 'administrateur/emplois/mes_emplois.html', context)

    except Exception as e:
        messages.error(request, f"Une erreur est survenue : {str(e)}")
        return render(request, 'administrateur/emplois/mes_emplois.html', {'salles': []})


# ======================================= email message send =========================================================
def _get_reservation_teacher_emails():
    qs = Reservation.objects.select_related('enseignant').values_list('enseignant__email', flat=True).distinct()
    return [e for e in qs if e]

def _get_emplois_teacher_emails():
    emplois = Emplois.objects.select_related('enseignement').all()
    emails = set()
    for e in emplois:
        if hasattr(e, 'enseignement') and e.enseignement:
            for enseignant in e.enseignement.enseignant_responsable.all():
                if enseignant.email:
                    emails.add(enseignant.email)
    return sorted(emails)

@login_required
@admin_required
@require_http_methods(["GET", "POST"])
def send_bulk_email_view(request):
    reservation_emails = _get_reservation_teacher_emails()
    emplois_emails = _get_emplois_teacher_emails()

    def to_choices(lst):
        return [(e, f"{e}") for e in lst]

    if request.method == "POST":
        form = BulkEmailForm(request.POST)
        mode = request.POST.get('mode', 'reservation')
        if mode == 'reservation':
            form.fields['recipients'].choices = to_choices(reservation_emails)
        else:
            form.fields['recipients'].choices = to_choices(emplois_emails)

        if form.is_valid():
            mode = form.cleaned_data['mode']
            recipients = form.cleaned_data['recipients']
            subject = form.cleaned_data['subject']
            body = form.cleaned_data['body']
            reservation_result = form.cleaned_data.get('reservation_result')

            if mode == 'reservation' and reservation_result:
                if reservation_result == 'success':
                    subject = f"[Réservation réussie] {subject}"
                else:
                    subject = f"[Réservation échouée] {subject}"

            successful_emails = []
            sent = 0
            failed = 0
            error_details = []
            
            # Test de configuration email
            from django.conf import settings
            print(f"EMAIL_BACKEND: {settings.EMAIL_BACKEND}")
            print(f"EMAIL_HOST: {settings.EMAIL_HOST}")
            print(f"EMAIL_PORT: {settings.EMAIL_PORT}")
            print(f"EMAIL_HOST_USER: {settings.EMAIL_HOST_USER}")
            print(f"EMAIL_USE_TLS: {settings.EMAIL_USE_TLS}")
            
            for email in recipients:
                try:
                    msg = EmailMessage(
                        subject=subject,
                        body=body,
                        from_email=settings.DEFAULT_FROM_EMAIL,
                        to=[email],
                    )
                    msg.send(fail_silently=False)
                    sent += 1
                    successful_emails.append(email)
                    print(f"Email envoyé avec succès à: {email}")
                except Exception as e:
                    failed += 1
                    error_msg = f"{email}: {str(e)}"
                    error_details.append(error_msg)
                    print(f"Échec envoi à {email}: {str(e)}")

            # Enregistrer le log UNIQUEMENT si au moins un email a été envoyé avec succès
            if successful_emails:
                EmailLog.objects.create(
                    type=mode,
                    recipients=",".join(successful_emails),
                    subject=subject,
                    body=body,
                    status=f"{sent} sent, {failed} failed"
                )

            if sent > 0:
                messages.success(request, f"E-mails envoyés avec succès : {sent}.")
            if failed > 0:
                # Afficher le premier échec pour debug
                first_error = error_details[0] if error_details else "Erreur inconnue"
                messages.error(request, f"Échecs d'envoi : {failed}. Premier échec: {first_error}")
                
            return redirect(reverse('accounts:send_bulk_email'))
    else:
        form = BulkEmailForm()
        form.fields['recipients'].choices = [(e, e) for e in reservation_emails]

    reservation_logs = EmailLog.objects.filter(type='reservation').order_by('-created_at')[:50]
    emplois_logs = EmailLog.objects.filter(type='emplois').order_by('-created_at')[:50]

    context = {
        'form': form,
        'reservation_emails': reservation_emails,
        'emplois_emails': emplois_emails,
        'reservation_logs': reservation_logs,
        'emplois_logs': emplois_logs,
    }
    return render(request, 'administrateur/emails/email.html', context)

@login_required
@admin_required
@csrf_exempt
def delete_email_log(request, log_id):
    if request.method == "POST":
        log = get_object_or_404(EmailLog, id=log_id)
        log.delete()
        return JsonResponse({"success": True})
    return JsonResponse({"success": False, "error": "Méthode non autorisée"}, status=405)

@login_required
@admin_required
@csrf_exempt
def delete_email_logs_bulk(request):
    if request.method == "POST":
        import json
        data = json.loads(request.body.decode("utf-8"))
        log_ids = data.get("log_ids", [])
        EmailLog.objects.filter(id__in=log_ids).delete()
        return JsonResponse({"success": True})
    return JsonResponse({"success": False, "error": "Méthode non autorisée"}, status=405)

# ==================================== email enseignant ======================================================
@teacher_required
@login_required
def enseignant_emails(request):
    # Récupérer l'email de l'enseignant connecté
    user_email = request.user.email
    
    # Filtrer les emails de réservation où l'enseignant est dans les destinataires
    emails = EmailLog.objects.filter(
        type='reservation'
    ).filter(
        recipients__icontains=user_email
    ).order_by('-created_at')
    
    # Pagination - 10 emails par page
    paginator = Paginator(emails, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    # Marquer les emails non lus (vous pouvez ajouter un champ 'read' dans le modèle si nécessaire)
    unread_count = emails.count()  # Pour l'instant, tous sont considérés comme non lus
    
    context = {
        'page_obj': page_obj,
        'emails': page_obj.object_list,
        'unread_count': unread_count,
        'total_emails': emails.count(),
        'user_email': user_email,
    }
    
    return render(request, 'enseignantpage/emails.html', context)

# ====================== indisponibilite enseignant ==============================================
@teacher_required
@login_required
def declarer_indisponibilite(request):
    if request.method == 'POST':
        enseignement_id = request.POST.get('enseignement_id')
        date_cours = request.POST.get('date_cours')  # Date au format dd/mm/yyyy
        horaire_cours = request.POST.get('horaire_cours')
        jour_semaine = request.POST.get('jour_semaine')
        salle_id = request.POST.get('salle_id')
        date_debut = request.POST.get('date_debut')  # Format yyyy-mm-dd
        date_fin = request.POST.get('date_fin')      # Format yyyy-mm-dd
        motif = request.POST.get('motif')
        detail = request.POST.get('detail', '')
        
        try:
            enseignement = Enseignement.objects.get(id=enseignement_id)
            
            # Vérifier si l'enseignant est bien responsable de cet enseignement
            if request.user not in enseignement.enseignant_responsable.all():
                messages.error(request, "Vous n'êtes pas responsable de cet enseignement.")
                return redirect('theme:mes_emplois')
            
            # Si vous voulez utiliser la date du cours au lieu des dates du formulaire
            # Convertir la date du cours de dd/mm/yyyy vers yyyy-mm-dd
            if date_cours:
                try:
                    day, month, year = date_cours.split('/')
                    date_cours_iso = f"{year}-{month}-{day}"
                    # Utiliser la date du cours pour date_debut et date_fin
                    date_debut = date_cours_iso
                    date_fin = date_cours_iso
                except ValueError:
                    # En cas d'erreur de conversion, utiliser les dates du formulaire
                    pass
            
            # Créer l'indisponibilité
            Indisponibilite.objects.create(
                enseignement=enseignement,
                enseignant=request.user,
                date_debut=date_debut,
                date_fin=date_fin,
                horaire=horaire_cours,
                jour_semaine=jour_semaine,
                motif=motif,
                detail=detail
            )
            
            messages.success(request, "Votre indisponibilité a été signalée avec succès.")
            
        except Enseignement.DoesNotExist:
            messages.error(request, "Enseignement non trouvé.")
        except Exception as e:
            messages.error(request, f"Erreur lors de la déclaration : {str(e)}")
    
    return redirect('theme:mes_emplois')

def formater_horaire_affichage(horaire_str):
    """
    Formate un horaire string pour l'affichage avec les minutes
    """
    try:
        if ' - ' in horaire_str:
            debut, fin = horaire_str.split(' - ')
            
            # Formater l'heure de début
            if 'h' in debut:
                if 'h30' in debut:
                    debut_formate = debut.strip()
                else:
                    debut_formate = f"{debut.strip()}h"
            else:
                # Convertir le format numérique simple (ex: 7, 10, 13)
                heures = int(debut.strip())
                debut_formate = f"{heures}h"
            
            # Formater l'heure de fin
            if 'h' in fin:
                if 'h30' in fin:
                    fin_formate = fin.strip()
                else:
                    fin_formate = f"{fin.strip()}h"
            else:
                # Convertir le format numérique simple (ex: 7, 10, 13)
                heures = int(fin.strip())
                fin_formate = f"{heures}h"
            
            return f"{debut_formate} - {fin_formate}"
        else:
            return horaire_str
    except (ValueError, IndexError):
        return horaire_str

@teacher_required
@login_required
def mes_indisponibilites(request):
    # Récupérer les indisponibilités de l'enseignant
    indisponibilites = Indisponibilite.objects.filter(
        enseignant=request.user
    ).order_by('-date_debut')
    
    # Calcul des statistiques
    today = timezone.now().date()
    start_of_week = today - timedelta(days=today.weekday())
    end_of_week = start_of_week + timedelta(days=6)
    start_of_month = today.replace(day=1)
    
    total_indisponibilites = indisponibilites.count()
    indisponibilites_semaine = indisponibilites.filter(
        date_debut__gte=start_of_week,
        date_debut__lte=end_of_week
    ).count()
    indisponibilites_mois = indisponibilites.filter(
        date_debut__gte=start_of_month
    ).count()
    indisponibilites_avenir = indisponibilites.filter(
        date_debut__gte=today
    ).count()
    
    # Traitement de l'ajout d'une nouvelle indisponibilité
    if request.method == 'POST' and 'enseignement' in request.POST and 'date_debut' in request.POST:
        enseignement_id = request.POST.get('enseignement')
        date_debut = request.POST.get('date_debut')
        
        try:
            Indisponibilite.objects.create(
                enseignant=request.user,
                enseignement_id=enseignement_id,
                date_debut=date_debut,
                date_fin=date_debut,
                motif="N/A",
                detail="N/A"
            )
            messages.success(request, "Indisponibilité ajoutée avec succès.")
        except Exception as e:
            messages.error(request, f"Erreur lors de l'ajout : {str(e)}")
        return redirect('accounts:mes_indisponibilites')
    
    # Traitement de la suppression simple
    if request.method == 'POST' and 'indispo_id' in request.POST:
        indispo_id = request.POST.get('indispo_id')
        try:
            indispo = Indisponibilite.objects.get(id=indispo_id, enseignant=request.user)
            enseignement_nom = indispo.enseignement.get_ues_display()
            indispo.delete()
            messages.success(request, f"L'indisponibilité pour {enseignement_nom} a été supprimée.")
        except Indisponibilite.DoesNotExist:
            messages.error(request, "Indisponibilité non trouvée.")
        return redirect('accounts:mes_indisponibilites')
    
    # Traitement de la suppression multiple
    if request.method == 'POST' and 'indispo_ids' in request.POST:
        indispo_ids = request.POST.get('indispo_ids', '').split(',')
        indispo_ids = [id for id in indispo_ids if id.strip()]
        
        if indispo_ids:
            try:
                indispos = Indisponibilite.objects.filter(
                    id__in=indispo_ids,
                    enseignant=request.user
                )
                count = indispos.count()
                indispos.delete()
                messages.success(request, f"{count} indisponibilité(s) supprimée(s) avec succès.")
            except Exception as e:
                messages.error(request, f"Erreur lors de la suppression : {str(e)}")
        return redirect('accounts:mes_indisponibilites')
    
    context = {
        'indisponibilites': indisponibilites,
        'total_indisponibilites': total_indisponibilites,
        'indisponibilites_semaine': indisponibilites_semaine,
        'indisponibilites_mois': indisponibilites_mois,
        'indisponibilites_avenir': indisponibilites_avenir,
    }
    
    return render(request, 'enseignantpage/visualiser_indisponibilite.html', context)


@login_required
@admin_required
def admin_indisponibilites_list(request):
    """
    Vue pour l'administration des indisponibilités des enseignants
    """
    # Récupérer tous les enseignants pour le filtre
    enseignants = User.objects.filter(
        role='enseignant', 
        is_active=True
    ).order_by('last_name', 'first_name')
    
    # Récupérer toutes les indisponibilités avec les relations
    indisponibilites_list = Indisponibilite.objects.select_related(
        'enseignant', 
        'enseignement'
    ).order_by('-created_at')
    
    # Appliquer les filtres
    search_query = request.GET.get('search', '')
    selected_enseignant = request.GET.get('enseignant', '')
    date_debut = request.GET.get('date_debut', '')
    date_fin = request.GET.get('date_fin', '')
    
    if search_query:
        indisponibilites_list = indisponibilites_list.filter(
            Q(enseignant__last_name__icontains=search_query) |
            Q(enseignant__first_name__icontains=search_query) |
            Q(enseignement__ue__nom__icontains=search_query) |
            Q(motif__icontains=search_query) |
            Q(detail__icontains=search_query)
        )
    
    if selected_enseignant:
        indisponibilites_list = indisponibilites_list.filter(
            enseignant_id=selected_enseignant
        )
    
    if date_debut:
        indisponibilites_list = indisponibilites_list.filter(
            date_debut__gte=date_debut
        )
    
    if date_fin:
        indisponibilites_list = indisponibilites_list.filter(
            date_fin__lte=date_fin
        )
    
    # Pagination
    page = request.GET.get('page', 1)
    paginator = Paginator(indisponibilites_list, 20)  # 20 éléments par page
    
    try:
        indisponibilites = paginator.page(page)
    except PageNotAnInteger:
        indisponibilites = paginator.page(1)
    except EmptyPage:
        indisponibilites = paginator.page(paginator.num_pages)
    
    context = {
        'indisponibilites': indisponibilites,
        'enseignants': enseignants,
        'total_indisponibilites': indisponibilites_list.count(),
        'search_query': search_query,
        'selected_enseignant': selected_enseignant,
        'date_debut': date_debut,
        'date_fin': date_fin,
        'page_obj': indisponibilites,  # Pour la pagination
    }
    
    return render(request, 'administrateur/indisponibilites/indispo.html', context)

# ===================================== reinisialiser le mot de pass ====================================



def ajax_password_reset(request):
    if request.method == 'POST':
        email = request.POST.get('email', '').strip()
        
        print(f"🔧 ÉTAPE 1: Email reçu: {email}")
        
        # Vérifier si l'utilisateur existe
        try:
            user = User.objects.get(email=email)
            print(f"🔧 ÉTAPE 2: Utilisateur trouvé - ID: {user.id}")
        except User.DoesNotExist:
            print(f"🔧 ÉTAPE 2: Utilisateur non trouvé")
            return JsonResponse({
                'success': False, 
                'error': 'Aucun compte trouvé avec cette adresse email.'
            })
        
        try:
            # Générer le token de réinitialisation
            token = default_token_generator.make_token(user)
            uid = urlsafe_base64_encode(force_bytes(user.pk))
            
            print(f"🔧 ÉTAPE 3: Token généré - UID: {uid}, Token: {token}")
            
            # Construction MANUELLE de l'URL
            domain = request.get_host()
            protocol = 'https' if request.is_secure() else 'http'
            reset_url = f"{protocol}://{domain}/accounts/reset/{uid}/{token}/"
            
            print(f"🔧 ÉTAPE 4: URL construite: {reset_url}")
            
            # Contenu de l'email - utiliser l'email au lieu du username problématique
            subject = "Réinitialisation de votre mot de passe SmartPlanU"
            
            message = f"""
Bonjour,

Vous avez demandé la réinitialisation de votre mot de passe SmartPlanU.

Cliquez sur le lien suivant pour créer un nouveau mot de passe :
{reset_url}

Ce lien expirera dans 24 heures.

Si vous n'avez pas fait cette demande, veuillez ignorer cet email.

Cordialement,
L'équipe SmartPlanU
            """
            
            # Envoyer l'email
            send_mail(
                subject=subject,
                message=message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[email],
                fail_silently=False,
            )
            
            print("✅ ÉTAPE 5: Email de réinitialisation envoyé avec SUCCÈS!")
            
            return JsonResponse({'success': True})
            
        except Exception as e:
            print(f"❌ ERREUR: {str(e)}")
            import traceback
            print(f"❌ TRACEBACK: {traceback.format_exc()}")
            
            return JsonResponse({
                'success': False, 
                'error': 'Erreur lors de l\'envoi de l\'email. Veuillez réessayer.'
            })
    
    return JsonResponse({
        'success': False, 
        'error': 'Méthode non autorisée.'
    })

# ======================================== gestion des jours feries ===========================================================


@login_required
def visualiser_jours_feries(request):
    search_query = ''
    
    if request.method == 'POST':
        if 'create' in request.POST:
            date = request.POST.get('date')
            description = request.POST.get('description')
            recurrant = 'recurrant' in request.POST
            
            try:
                JourFerie.objects.create(
                    date=date,
                    description=description,
                    recurrant=recurrant
                )
                messages.success(request, 'Jour férié ajouté avec succès !')
            except IntegrityError:
                messages.error(request, 'Un jour férié avec cette date existe déjà.')
            except Exception as e:
                messages.error(request, f'Erreur lors de la création: {str(e)}')
            
            return redirect('accounts:visualiser_jours_feries')
        
        elif 'update' in request.POST:
            jour_ferie_id = request.POST.get('id')
            date = request.POST.get('date')
            description = request.POST.get('description')
            recurrant = 'recurrant' in request.POST
            
            try:
                jour_ferie = JourFerie.objects.get(id=jour_ferie_id)
                jour_ferie.date = date
                jour_ferie.description = description
                jour_ferie.recurrant = recurrant
                jour_ferie.save()
                messages.success(request, 'Jour férié mis à jour avec succès !')
            except JourFerie.DoesNotExist:
                messages.error(request, 'Jour férié non trouvé.')
            except IntegrityError:
                messages.error(request, 'Un jour férié avec cette date existe déjà.')
            
            return redirect('accounts:visualiser_jours_feries')
        
        elif 'delete' in request.POST:
            jour_ferie_id = request.POST.get('id')
            try:
                JourFerie.objects.get(id=jour_ferie_id).delete()
                messages.success(request, 'Jour férié supprimé avec succès !')
            except JourFerie.DoesNotExist:
                messages.error(request, 'Jour férié non trouvé.')
            
            return redirect('accounts:visualiser_jours_feries')
        
        elif 'search' in request.POST:
            search_query = request.POST.get('query', '')
            jours_feries_list = JourFerie.objects.filter(
                Q(description__icontains=search_query) |
                Q(date__icontains=search_query)
            )
    else:
        jours_feries_list = JourFerie.objects.all()

    # Statistiques
    total_jours_feries = JourFerie.objects.count()
    total_recurrents = JourFerie.objects.filter(recurrant=True).count()
    total_ponctuels = JourFerie.objects.filter(recurrant=False).count()

    # Prochains jours fériés (dans les 30 prochains jours)
    from datetime import date, timedelta
    aujourdhui = date.today()
    dans_30_jours = aujourdhui + timedelta(days=30)
    
    prochains_feries = []
    for jf in JourFerie.objects.all():
        if jf.recurrant:
            # Pour les récurrents, créer la date pour cette année
            try:
                date_cette_annee = date(aujourdhui.year, jf.date.month, jf.date.day)
                if aujourdhui <= date_cette_annee <= dans_30_jours:
                    prochains_feries.append({
                        'date': date_cette_annee,
                        'description': jf.description,
                        'recurrant': True
                    })
            except ValueError:
                continue
        else:
            # Pour les ponctuels, vérifier la date exacte
            if aujourdhui <= jf.date <= dans_30_jours:
                prochains_feries.append({
                    'date': jf.date,
                    'description': jf.description,
                    'recurrant': False
                })
    
    # Trier par date
    prochains_feries.sort(key=lambda x: x['date'])

    context = {
        'jours_feries': jours_feries_list,
        'total_jours_feries': total_jours_feries,
        'total_recurrents': total_recurrents,
        'total_ponctuels': total_ponctuels,
        'prochains_feries': prochains_feries[:5],
        'search_query': search_query,
    }
    return render(request, 'administrateur/jours_feries/visualiser_jours_feries.html', context)