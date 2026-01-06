from django.urls import path
from . import views

app_name = 'theme'
urlpatterns = [
    path('', views.acceuil, name='home'),
    
    # ======================= interface admin =======================
    
    path('administrateur/', views.page_administrateur, name='page_admin'),
    
    
     #path('profil/', views.profil, name='profil'),
    #path('administrateur/salles/', views.salles, name='salles'),
    # ======================= gestion des campus ===============#
    path('administrateur/campus/',views.visualiser_campus, name='visualiser_campus'),
    path('administrateur/campus/importer/', views.upload_campus, name='importer_campus'),
    path('administrateur/campus/exporter/', views.export_pdf_campus, name='exporter_campus_pdf'),
    # ======================= gestion des filieres ===============#
    path('administrateur/filiere/',views.visualiser_filiere, name='visualiser_filiere'),
    path('administrateur/filiere/importer/', views.upload_filiere, name='upload_filiere'),
    path('administrateur/filiere/exporter/', views.export_pdf_filieres, name='exporter_filiere_pdf'),
    # ======================= gestion des materiels ===============#
    path('administrateur/materiel/',views.visualiser_materiel, name='visualiser_materiel'),
    path('administrateur/materiel/exporter/', views.export_pdf_materiels, name='exporter_materiels_pdf'),
    # ======================= gestion des salles ====================#
    path('administrateur/salles/',views.visualiser_salle, name='visualiser_salle'),
    path('administrateur/salles/importer/', views.upload_salle, name='importer_salles'),
    path('administrateur/salles/exporter/', views.exporter_salles_pdf, name='exporter_salles_pdf'),
    # ================================= gestion des etudiants =============
    path('administrateur/etudiant/',views.visualiser_etudiants, name='visualiser_etudiants'),
    path('administrateur/etudiant/exporter/', views.export_pdf_etudiants, name='exporter_etudiants'),
    # ================================== gestion des enseignants ========================
    path('administrateur/enseignant/',views.visualiser_enseignants, name='visualiser_enseignants'),
    path('administrateur/enseignant/<int:enseignant_id>/details/', views.enseignant_details_api, name='enseignant_details_api'),
    path('administrateur/enseignant/importer', views.upload_enseignant, name = 'importer_enseignants'),
    path('administrateur/enseignant/exporter', views.export_pdf_enseignants, name = 'exporter_enseignants'),
    # ======================== gestion des unites d'enseignement ======================== #
    path('administrateur/ue/', views.visualiser_ue, name='visualiser_ue'),
    path('administrateur/ue/exporter/', views.export_pdf_ue, name='exporter_ues'),
    path('administrateur/importer/', views.upload_ue, name='importer_ues'),
    #=========================== gestion des enseignements ==========================
    path('administrateur/enseignement/', views.visualiser_enseignements, name='visualiser_enseignement'),
    path('administrateur/info_ue/', views.get_info_ue, name='info_ue'),
    path('administrateur/enseignement/importer/', views.upload_enseignement, name='importer_enseignements'),
    path('administrateur/enseignement/exporter/', views.export_pdf_enseignements, name='exporter_enseignements'),
    # =================================== gestion emplois de temps ======================
    
    path('administrateur/emploi_du_temps/', views.emplois_temps, name='emplois_temps'),
    path('administrateur/emploi_du_temps/<str:cycle>', views.emplois_temps, name='emplois_temps'),
    path('administrateur/add_emploi/',views.show_add_emploi, name='show_add_emploi'),
    path('administrateur/store_emploi/',views.store_emploi,name='store_emploi'),
    path('administrateur/delete-emploi-cell/<int:emploi_id>/', views.delete_emploi_by_cell, name='delete_emploi_by_cell'),
    path('administrateur/export_pdf_emploi/', views.admin_export_pdf, name='admin_export_pdf'),
    path("administrateur/clear-salle-warning/", views.clear_salle_warning, name="clear_salle_warning"),

   #============================= interface enseignant ==============================
    path('enseignant/', views.visualiser_enseignements_enseignant, name='page_enseignant'),
    path('enseignant/mes_emplois/', views.mes_emplois_temps_teacher, name='mes_emplois'),
    path('enseignant/enseignement/exporter/', views.export_pdf_enseignements_enseignant, name='exporter_enseignements_enseignant'),
    path('enseignant/emplois/exporter/', views.enseignant_emplois_export_pdf, name='exporter_emplois_enseignant'),
    #path('enseignant/reservation/export_pdf/', views.exporter_reservation, name='generer_pdf_reservation'),
    #path('enseignant/reservation/detail_reservation/', views.details_reservation, name='details_reservation'),


    #============================= interface etudiant ==============================
    path('etudiant/', views.page_etudiant, name='page_etudiant'),
    path('etudiant/mes_emplois/', views.mes_emplois_temps_student, name='mes_emplois_student'),
    path('etudiant/emploi-du-temps/export-pdf/', views.exporter_emploi_temps_pdf, name='exporter_emploi_temps_pdf'),

    
    
    #===========================================================================================#
    
    
   
    path('', views.page_administrateur, name='page_administrateur'),
   
]