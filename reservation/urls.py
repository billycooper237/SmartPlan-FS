from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

# Configuration du routeur pour les API REST
router = DefaultRouter()

app_name = 'reservation'

urlpatterns = [

    #============================ enseignant =========================#
    path('enseignant/signaler-incident/', views.signaler_incident, name='signaler_incident'),
    path('enseignant/enregistrer-incident/', views.enregistrer_incident, name='enregistrer_incident'),
    path('enseignant/creer-reservations/', views.creer_reservations , name ='creer_reservations'),
    path('enseignant/modifier-profil-enseignant/', views.modifier_profil_enseignant, name='modifier_profil_enseignant'),
    #============================ administrateur =========================#
    path('administrateur/gerer-incident/', views.gestion_incidents , name ='gerer_incident'),
    path('administrateur/gerer-reservation/', views.admin_gestion_reservations , name = 'admin_gestion_reservations'),
    path('administrateur/modifier-profil-administrateur/', views.modifier_profil_administrateur, name='modifier_profil_administrateur'),
    #===================================== etudiant =========================#
    path('etudiant/signaler-incident/', views.signaler_incident_etudiant , name ='signaler_incident_etudiant'),
    path('etudiant/enregistrer-incident/', views.enregistrer_incident_etudiant , name ='enregistrer_incident_etudiant'),
    path('etudinat/profil/',views.modifier_profil , name = 'modifier_profil'),
    path('etudiant/abscence-enseignant/', views.abscence_enseignant, name ='abscence_enseignant')
    #=========================== gestion des reservations ===================================#
   

]

