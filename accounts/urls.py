from django.urls import path, reverse_lazy
from rest_framework.routers import DefaultRouter
from . import views
from allauth.account import views as allauth_views
from django.contrib.auth import views as auth_views

# Configuration du routeur pour les API REST
router = DefaultRouter()

app_name = 'accounts'

urlpatterns = [
    path('login/', views.login_view, name='login'),
    path('register/', views.register, name='register'),
    path('validate-email/', views.validate_email_view, name='validate_email'),
    path('logout/', views.logout, name='logout'),
    path('manage-roles/', views.manage_user_roles, name='manage_user_roles'),
    path('profile/', views.profile_view, name='profile'),
    path('clear-session-message/', views.clear_session_message, name='clear_session_message'),
    # ======================== administrateur =================================
    path('administrateur/change-password/', views.change_password, name='password_change'),
    path('administrateur/gestion-utilisateurs/', views.gestion_utilisateurs, name='gestion_utilisateurs'),
    path('administrateur/changer-role/<int:user_id>/', views.changer_role_utilisateur, name='changer_role_utilisateur'),
    path('administrateur/mes-emplois-temps/', views.emplois_admin_view, name='emplois_admin_view'),
    path('administrateur/envoyer-mails/', views.send_bulk_email_view, name='send_bulk_email'),
    path('administrateur/delete-email-log/<int:log_id>/', views.delete_email_log, name='delete_email_log'),
    path('administrateur/delete-email-logs-bulk/', views.delete_email_logs_bulk, name='delete_email_logs_bulk'),
    path('administrateur/indisponibilites/', views.admin_indisponibilites_list, name='admin_indisponibilites_list'),
    path('administrateur/jours-feries/',  views.visualiser_jours_feries, name='visualiser_jours_feries'),
    # ====================================== enseignant =======================================================
    path('enseignant/email/', views.enseignant_emails, name ='enseignant_emails'),
    path('enseignant/indisponibilite/', views.declarer_indisponibilite , name = 'declarer_indisponibilite'),
    path('enseignant/mes-indisponibilites', views.mes_indisponibilites, name = 'mes_indisponibilites'),
    # ============================================= password =================================================
    # Réinitialisation de mot de passe - CORRECTION DES NOMS
    path('password_reset/', views.ajax_password_reset, name='password_reset'),
    
    # Pages de confirmation - CORRECTION: Utiliser le namespace 'accounts'
    path('password_reset/done/', 
         auth_views.PasswordResetDoneView.as_view(
             template_name='accounts/password_reset_done.html'
         ), name='password_reset_done'),
    
    path('reset/<uidb64>/<token>/', 
         auth_views.PasswordResetConfirmView.as_view(
             template_name='accounts/password_reset_confirm.html',
             success_url=reverse_lazy('accounts:password_reset_complete')
         ), name='password_reset_confirm'), # CORRECTION: Ce nom doit correspondre
    
    path('reset/done/', 
         auth_views.PasswordResetCompleteView.as_view(
             template_name='accounts/password_reset_complete.html'
         ), name='password_reset_complete'),
]


