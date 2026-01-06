from django.db import models
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.utils import timezone
from datetime import datetime, time, timedelta
from django.db import transaction
import re
from accounts.models import Filiere 
from django.conf import settings
from django.core.validators import RegexValidator
from accounts.models import User


class Campus(models.Model):
    nom = models.CharField(max_length=50, unique=True)
    localisation = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add= True)
    updated_at = models.DateTimeField(auto_now= True )

    class Meta:
        verbose_name = "Campus"
        verbose_name_plural = "Campus"

    def __str__(self):
        return self.nom

        


class UniteEnseignement(models.Model):
    """
    Modèle ajusté pour un cours, avec un type et un enseignant responsable.
    Un cours est maintenant lié à une seule filière.
    """

    code = models.CharField(max_length=20, unique=True)
    denomination = models.CharField(max_length=100)
    nombre_credit = models.PositiveIntegerField()
    
    # CHANGEMENT : La relation est maintenant une clé étrangère vers une seule filière.
    filiere = models.ForeignKey('accounts.Filiere', on_delete=models.CASCADE, related_name='UnitesEnseignement')
    options = models.CharField(max_length=100, null=True)
    created_at = models.DateTimeField(auto_now_add= True)
    updated_at = models.DateTimeField(auto_now= True )

    
    class Meta:
        verbose_name = 'Unite Enseignement'
        verbose_name_plural = 'Unite Enseignement'

    def __str__(self):
        return f"{self.code} - {self.denomination}  ({self.filiere.nom} | {self.filiere.niveau})"



    def get_nombre_etudiants_filiere(self):
        """Retourne le nombre d'étudiants de la filière"""
        return self.filiere.nombre_etudiants
        
        


class Enseignement(models.Model):
    """ model pour les enseignements """
    ue = models.ForeignKey(
        'UniteEnseignement',
        related_name='enseignements',
        on_delete=models.CASCADE
    )
    # L'enseignant responsable du cours. Différent de l'enseignant qui donne une session spécifique (dans Réservation).
    enseignant_responsable =models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name='enseignements',
        limit_choices_to={'role': 'enseignant'},
        verbose_name="Enseignants"
    )
    semestre = models.CharField(max_length=20)
    volume_horaire = models.PositiveIntegerField(default=0)
    volume_horaire_planifie = models.FloatField(default=0)
    annee_academique = models.CharField(max_length=20)
    nombre_etudiants = models.PositiveIntegerField(default=0, verbose_name="Nombre d'étudiants")
    created_at = models.DateTimeField(auto_now_add= True)
    updated_at = models.DateTimeField(auto_now= True )

    class Meta:
        verbose_name = 'Enseignement'
        verbose_name_plural = 'Enseignements'
        
    def __str__(self):
        return f"{self.ue.code} ({self.semestre})"
    
    def get_ues_display(self):
        return self.ue.code
    
    def get_enseignants_display(self):
        return ", ".join([f"{e.last_name} {e.first_name}" for e in self.enseignant_responsable.all()])
    
        
        # Prendre le maximum des effectifs des filières des UEs
    def save(self, *args, **kwargs):
        """Override save pour ajuster automatiquement le nombre d'étudiants"""
        super().save(*args, **kwargs)
        
            
            
            
class Emplois(models.Model):
    enseignement = models.ForeignKey(Enseignement, on_delete=models.CASCADE)
    horaire = models.CharField(max_length=100)
    date = models.DateField()
    jour_index = models.PositiveIntegerField()
    filiere = models.ForeignKey(Filiere, on_delete=models.CASCADE, related_name='emplois')
    salle = models.ForeignKey('reservation.Salle', on_delete=models.CASCADE,related_name='emplois')
    date_debut = models.DateField()
    date_fin = models.DateField()
    semestre = models.CharField(max_length=20)
    duree_creneau = models.FloatField(default=2.0, verbose_name="Durée du créneau (heures)")
    created_at = models.DateTimeField(auto_now_add= True)
    updated_at = models.DateTimeField(auto_now= True )
    class Meta:
        verbose_name = 'emplois'
        verbose_name_plural = 'emplois'
        
    def __str__(self):
        return f"{self.enseignement} - {self.horaire} - {self.date} - {self.filiere} - {self.salle}"
    
    

