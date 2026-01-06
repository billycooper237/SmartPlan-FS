from django.db import models
from django.core.exceptions import ValidationError
from django.utils import timezone
from datetime import time, date
from django.conf import settings
from accounts.models import User, Filiere


from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver

from django.db import models
from django.core.exceptions import ValidationError
from datetime import date, time

class Salle(models.Model):
    
    
    class StatutSalle(models.TextChoices):
        DISPONIBLE = 'DISPONIBLE', 'Disponible'
        RESERVEE = 'RESERVEE', 'Réservée'
        INDISPONIBLE = 'INDISPONIBLE', 'Indisponible'
        MAINTENANCE = 'MAINTENANCE', 'En maintenance'

    nom = models.CharField(max_length=50, verbose_name="Nom de la salle")
    capacite = models.PositiveIntegerField(verbose_name="Capacité")
    campus = models.ForeignKey('emploi_du_temps.Campus', on_delete=models.CASCADE, verbose_name="Campus")
    statut = models.CharField(max_length=15, choices=StatutSalle.choices, default=StatutSalle.DISPONIBLE, verbose_name="Statut")
    horaire_ouverture = models.TimeField(default=time(7, 0))
    horaire_fermeture = models.TimeField(default=time(23, 0))
    created_at = models.DateTimeField(auto_now_add= True)
    updated_at = models.DateTimeField(auto_now= True)

    class Meta:
        verbose_name = "Salle"
        verbose_name_plural = "Salles"
        unique_together = ('nom', 'campus')

    def __str__(self):
        return f"{self.nom} - {self.campus.nom}"

    def clean(self):
        """Validation des horaires"""
        super().clean()
        if self.horaire_fermeture <= self.horaire_ouverture:
            raise ValidationError("L'horaire de fermeture doit être après l'horaire d'ouverture")

    def est_disponible(self, date_reservation: date, heure_debut: time, heure_fin: time, exclure_reservation_id: int = None) -> bool:
        """
        Vérifie si la salle est disponible pour un créneau spécifique
        """
        # Vérification du statut général
        if self.statut != self.StatutSalle.DISPONIBLE:
            return False
        
        # Validation des heures
        if not isinstance(heure_debut, time) or not isinstance(heure_fin, time):
            raise TypeError("Les heures doivent être des objets de type datetime.time")
        
        if heure_fin <= heure_debut:
            raise ValidationError("L'heure de fin doit être strictement postérieure à l'heure de début.")
        
        # Vérification des horaires d'ouverture
        if heure_debut < self.horaire_ouverture or heure_fin > self.horaire_fermeture:
            return False
        
        # Vérification des conflits de réservation
      # Import ici pour éviter les imports circulaires
        
        conflits = Reservation.objects.filter(
            salle=self,
            date_reservation=date_reservation,
            heure_debut__lt=heure_fin,
            heure_fin__gt=heure_debut,
            statut__in=['confirmee', 'en_attente']  # Both confirmed and pending
        )
        
        if exclure_reservation_id:
            conflits = conflits.exclude(id=exclure_reservation_id)
            
        return not conflits.exists()

    def peut_etre_reservee(self, date_reservation: date = None, heure_debut: time = None, heure_fin: time = None) -> bool:
        """Vérifie si la salle peut être réservée"""
        if date_reservation and heure_debut and heure_fin:
            return self.est_disponible(date_reservation, heure_debut, heure_fin)
        return self.statut == self.StatutSalle.DISPONIBLE

    def reserver(self):
        """Marque la salle comme réservée"""
        if self.statut == self.StatutSalle.DISPONIBLE:
            self.statut = self.StatutSalle.RESERVEE
            self.save()
            return True
        return False

    def liberer(self):
        """Libère la salle (rend disponible)"""
        if self.statut == self.StatutSalle.RESERVEE:
            self.statut = self.StatutSalle.DISPONIBLE
            self.save()
            return True
        return False

    def mettre_en_maintenance(self):
        """Met la salle en maintenance (indisponible)"""
        self.statut = self.StatutSalle.MAINTENANCE
        self.save()

    def rendre_indisponible(self):
        """Rend la salle indisponible"""
        self.statut = self.StatutSalle.INDISPONIBLE
        self.save()

    def remettre_en_service(self):
        """Remet la salle en service (disponible)"""
        self.statut = self.StatutSalle.DISPONIBLE
        self.save()

    # Propriétés pour la compatibilité (lecture seule)
    @property
    def disponibilite(self):
        """Ancien champ - lecture seule pour compatibilité"""
        return self.statut == self.StatutSalle.DISPONIBLE

    @property
    def est_reserve(self):
        """Ancien champ - lecture seule pour compatibilité"""
        return self.statut == self.StatutSalle.RESERVEE

    # Propriétés pour le frontend
    @property
    def statut_couleur(self):
        """Retourne la classe CSS pour la couleur du statut"""
        if self.statut == self.StatutSalle.DISPONIBLE:
            return "text-success"
        elif self.statut == self.StatutSalle.RESERVEE:
            return "text-warning"
        elif self.statut in [self.StatutSalle.INDISPONIBLE, self.StatutSalle.MAINTENANCE]:
            return "text-danger"

    @property
    def statut_icone(self):
        """Retourne l'icône Font Awesome pour le statut"""
        if self.statut == self.StatutSalle.DISPONIBLE:
            return "fa-door-open"
        elif self.statut == self.StatutSalle.RESERVEE:
            return "fa-lock"
        elif self.statut == self.StatutSalle.INDISPONIBLE:
            return "fa-times-circle"
        elif self.statut == self.StatutSalle.MAINTENANCE:
            return "fa-wrench"

    @property
    def horaires_affichage(self):
        """Format d'affichage des horaires"""
        return f"{self.horaire_ouverture.strftime('%H:%M')} - {self.horaire_fermeture.strftime('%H:%M')}"

    def verifier_horaires_compatibles(self, heure_debut: time, heure_fin: time) -> bool:
        """Vérifie si le créneau est dans les horaires d'ouverture"""
        return (heure_debut >= self.horaire_ouverture and 
                heure_fin <= self.horaire_fermeture and
                heure_debut < heure_fin)

class Materiel(models.Model):
    
    class TypeMateriel(models.TextChoices):
        INFORMATIQUE = 'INFORMATIQUE', 'Matériel informatique'
        AUDIOVISUEL = 'AUDIOVISUEL', 'Équipement audiovisuel'
        SCIENTIFIQUE = 'SCIENTIFIQUE', 'Matériel scientifique'
        AUTRE = 'AUTRE', 'Autre équipement'
        
    class EtatMateriel(models.TextChoices):
        NEUF = 'NEUF', 'Neuf'
        BON = 'BON', 'Bon état'
        MOYEN = 'MOYEN', 'État moyen'
        REPARATION = 'REPARATION', 'En réparation'
    
    class StatutMateriel(models.TextChoices):
        DISPONIBLE = 'DISPONIBLE', 'Disponible'
        RESERVE = 'RESERVE', 'Réservé'
        INDISPONIBLE = 'INDISPONIBLE', 'Indisponible'
    
    nom = models.CharField(max_length=100)
    reference = models.CharField(max_length=50, unique=True)
    type_materiel = models.CharField(max_length=20, choices=TypeMateriel.choices)
    etat = models.CharField(max_length=20, choices=EtatMateriel.choices, default=EtatMateriel.BON)
    salle_affectee = models.ForeignKey('Salle', on_delete=models.SET_NULL, null=True, blank=True, related_name='materiels')
    quantite = models.PositiveIntegerField(default=1)
    quantite_reservee = models.IntegerField(default=0)  # Quantité déjà réservée
    statut = models.CharField(
        max_length=20,
        choices=StatutMateriel.choices,
        default=StatutMateriel.DISPONIBLE
    )
    # SUPPRIMER ces deux champs :
    # disponibilite = models.BooleanField(default=True)
    # est_reserve = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add= True)
    updated_at = models.DateTimeField(auto_now= True)
    class Meta:
        verbose_name = "Matériel"
        verbose_name_plural = "Matériels"
        ordering = ['type_materiel', 'nom']
        
    def __str__(self):
        return f"{self.nom} ({self.reference})"
    
    
    @property
    def quantite_disponible(self):
        return self.quantite - self.quantite_reservee
    

    @property
    def est_disponible(self,quantite_demandee=1, date_reservation: date = None, heure_debut: time = None, heure_fin: time = None, exclure_reservation_id: int = None) -> bool:
        """
        Vérifie si le matériel est disponible pour réservation
        """
        # Vérification du statut général
        if self.statut != self.StatutMateriel.DISPONIBLE:
            return False
        
        # Si en réparation, indisponible
        if self.etat == self.EtatMateriel.REPARATION:
            return False
        
        # Si pas de date/heure spécifiées, retourne la disponibilité générale
        if not date_reservation or not heure_debut or not heure_fin:
            return True
        if self.quantite_disponible >= quantite_demandee:
            return True
        
        # Validation des heures  
        # Vérification des conflits de réservation
       # Import ici pour éviter les imports circulaires
        
        conflits = Reservation.objects.filter(
            materiels=self,
            date_reservation=date_reservation,
            heure_debut__lt=heure_fin,
            heure_fin__gt=heure_debut,
            statut__in=['confirmee', 'en_attente']
        )
        
        if exclure_reservation_id:
            conflits = conflits.exclude(id=exclure_reservation_id)
                
        return not conflits.exists()
    
    # Méthodes utilitaires
    def peut_etre_reserve(self, date_reservation: date = None, heure_debut: time = None, heure_fin: time = None) -> bool:
        return self.est_disponible(date_reservation, heure_debut, heure_fin)
    
    def reserver(self):
        """Marque le matériel comme réservé"""
        if self.statut == self.StatutMateriel.DISPONIBLE:
            self.statut = self.StatutMateriel.RESERVE
            self.save()
            return True
        return False
    
    def liberer(self):
        """Libère le matériel (rend disponible)"""
        if self.statut == self.StatutMateriel.RESERVE:
            self.statut = self.StatutMateriel.DISPONIBLE
            self.save()
            return True
        return False
    
    def mettre_en_maintenance(self):
        """Met le matériel en maintenance (indisponible)"""
        self.statut = self.StatutMateriel.INDISPONIBLE
        self.etat = self.EtatMateriel.REPARATION
        self.save()
    
    def remettre_en_service(self, nouvel_etat=EtatMateriel.BON):
        """Remet le matériel en service"""
        self.statut = self.StatutMateriel.DISPONIBLE
        self.etat = nouvel_etat
        self.save()
    
    # Propriétés pour le frontend
    @property
    def est_reserve(self):
        """Property pour la compatibilité (lecture seule)"""
        return self.statut == self.StatutMateriel.RESERVE
    
    @property
    def disponibilite(self):
        """Property pour la compatibilité (lecture seule)"""
        return self.statut == self.StatutMateriel.DISPONIBLE
    

# Assurez-vous d'avoir le modèle Reservation importé
# from .reservation import Reservation
class Reservation(models.Model):
    
    class TypeReservation(models.TextChoices):
        SALLE = 'salle', 'Salle'
        MATERIEL = 'materiel', 'Matériel'
        SALLE_ET_MATERIEL = 'salle_et_materiel', 'Salle et Matériel'

    cours = models.ForeignKey('emploi_du_temps.UniteEnseignement', on_delete=models.CASCADE, related_name='reservations')
    enseignant = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, limit_choices_to={'role': 'enseignant'}, related_name='reservations_enseignees')
    salle = models.ForeignKey('Salle', on_delete=models.CASCADE, null=True, blank=True)
    materiels_reserves = models.ManyToManyField('Materiel', blank=True)

    date_reservation = models.DateField()
    heure_debut = models.TimeField()
    heure_fin = models.TimeField()
    statut = models.BooleanField(default=False)
    type_reservation = models.CharField(max_length=17, choices=TypeReservation.choices, default=TypeReservation.SALLE, editable=False)

    date_creation = models.DateTimeField(auto_now_add=True)
    date_modification = models.DateTimeField(auto_now=True)
    
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='reservations_creees')
    confirmed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='reservations_confirmees')
    confirmation_date = models.DateTimeField(null=True, blank=True)
    motif = models.CharField(max_length=200, blank=True,default='')
    class Meta:
        ordering = ['-date_reservation', 'heure_debut']
        unique_together = [('salle', 'date_reservation', 'heure_debut'), ('enseignant', 'date_reservation', 'heure_debut')]
    

    







