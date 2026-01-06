from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from datetime import datetime , timezone
from django.core.exceptions import ValidationError, PermissionDenied
from django.utils import timezone
from django.db import transaction
from django.db import transaction
from django.db.models import Q
from django.core.mail import send_mail
from django.conf import settings
from django.db import models
from django.template.loader import render_to_string
from PIL import Image
from io import BytesIO
import os
from django.core.files.base import ContentFile



class Filiere(models.Model):
    """Modèle pour les filières d'études"""
    nom = models.CharField(max_length=100, verbose_name="Nom de la filière")
    description = models.TextField(blank=True)
    cycle = models.CharField(max_length=100)
    niveau = models.CharField(max_length=100)
    nombre_etudiants = models.PositiveIntegerField(default=0, editable=False, verbose_name="Nombre d'étudiants")
    created_at = models.DateTimeField(auto_now_add= True)
    updated_at = models.DateTimeField(auto_now= True )



    class Meta:
        verbose_name = "Filière"
        verbose_name_plural = "Filières"
        
        
    def __str__(self):
        return f"{self.nom}/({self.niveau})"


class CustomUserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError('The Email field must be set')
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('is_active', True)

        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True.')
        
        if 'first_name' not in extra_fields or not extra_fields['first_name']:
            raise ValueError('Superuser must have a first_name.')
        if 'last_name' not in extra_fields or not extra_fields['last_name']:
            raise ValueError('Superuser must have a last_name.')

        return self.create_user(email, password, **extra_fields)
# fonction pour charger la photo de profile    
def user_profile_upload_path(instance, filename):
    """Chemin de stockage des photos de profil"""
    return f'users/user_{instance.id}/profile/{filename}'


class User(AbstractUser):
    class Role(models.TextChoices):
        administrateur = 'administrateur', 'Administrateur'
        enseignant = 'enseignant', 'Enseignant'
        etudiant = 'etudiant', 'Étudiant'
    username = None
    email = models.EmailField(unique=True)
    disponible = models.BooleanField(default=True)
    derniere_indisponibilite = models.DateTimeField(null=True, blank=True)
    objects = CustomUserManager() # Assign the custom manager
    filiere = models.ForeignKey(Filiere, on_delete=models.SET_NULL, null=True, blank=True, help_text="Filière de l'étudiant.")
    matricule = models.CharField(max_length=100, unique=True, null=True, blank=True, help_text="Requis uniquement pour les étudiants.")
    role = models.CharField(max_length=15, choices=Role.choices, default=Role.etudiant)
    sexe = models.CharField(max_length=10, choices=[
        ('M', 'Masculin'),
        ('F', 'Féminin'),
    ], null=True, blank=True)
    specialite = models.CharField(max_length=100, null=True, blank=True, help_text="Spécialité de l'enseignant.")
    ancien_role = models.CharField(max_length=15, choices=Role.choices, null=True, blank=True, verbose_name="Ancien Rôle")
    
    photo = models.ImageField(
        upload_to=user_profile_upload_path,
        blank=True,
        null=True,
        verbose_name='Photo de profil',
        help_text='Téléchargez votre photo de profil (JPG, PNG, GIF - max 5MB)'
    )
    created_at = models.DateTimeField(auto_now_add= True)
    updated_at = models.DateTimeField(auto_now= True)

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['first_name', 'last_name']

    class Meta:
        verbose_name = "Utilisateur"
        verbose_name_plural = "Utilisateurs"
        
    def get_full_name(self):
        return f"{self.first_name} {self.last_name}"

    def save(self, *args, **kwargs):
        # Handle is_staff based on role
        if self.role == self.Role.etudiant :
            if not self.matricule:
                raise ValidationError("Le matricule est requis pour les étudiants.")
            self.specialite = None  # Ensure specialite is None for students
            
            
        elif self.role == self.Role.enseignant:
            self.matricule = None
            self.filiere = None  # Ensure filiere is None if role is not student

        # Sauvegarde l'utilisateur pour avoir un ID
        super().save(*args, **kwargs)
        # Redimensionner la photo si elle existe
        if self.photo:
            self.resize_photo()
    
    def resize_photo(self):
        try:
            if self.photo and hasattr(self.photo, 'path'):
                # Skip resizing for SVG files
                if self.photo.name.lower().endswith('.svg'):
                    return

                img = Image.open(self.photo.path)
                
                # Vérifier le format de l'image
                if img.mode in ('RGBA', 'P'):
                    img = img.convert('RGB')
                 # Redimensionner en conservant le ratio
                output_size = (300, 300)
                img.thumbnail(output_size, Image.Resampling.LANCZOS)
                # Créer une image carrée avec fond blanc
                new_img = Image.new('RGB', output_size, (255, 255, 255))
                # Calculer la position pour centrer l'image
                x = (output_size[0] - img.size[0]) // 2
                y = (output_size[1] - img.size[1]) // 2
                
                new_img.paste(img, (x, y))
                
                # Sauvegarder l'image redimensionnée
                temp_file = BytesIO()
                new_img.save(temp_file, format='JPEG', quality=85)
                temp_file.seek(0)
                
                 # Remplacer le fichier original
                self.photo.save(
                    os.path.basename(self.photo.name),
                    ContentFile(temp_file.read()),
                    save=False
                )
                temp_file.close()
                super().save(update_fields=['photo'])
        except Exception as e:
            print(f"Erreur lors du redimensionnement: {e}")
            
    def get_photo_url(self):
        """Retourne l'URL de la photo ou une image par défaut"""
        if self.photo and hasattr(self.photo, 'url'):
            return self.photo.url
        return '/static/images/default-avatar.png'
        
    def has_photo(self):
        return bool(self.photo)

    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.role})"
    
    
    @property
    def is_admin_user(self):
        return self.role == self.Role.administrateur

    @property
    def is_teacher_user(self):
        return self.role == self.Role.enseignant

    @property
    def is_student_user(self):
        return self.role == self.Role.etudiant

     # --- NOUVEAU : Méthode de notification interne ---
    def _notify_admin(self, indisponibilite):
        """Méthode interne pour notifier les administrateurs d'une nouvelle demande."""
        try:
            # Récupère la liste des emails des administrateurs
            admin_emails = list(User.objects.filter(role=self.Role.ADMINISTRATEUR, is_active=True).values_list('email', flat=True))
            
            if not admin_emails:
                Journal.objects.create(acteur=self, action="notification_failed", details="Aucun email d'administrateur configuré.")
                return

            sujet = f"Nouvelle demande d'indisponibilité - {self.get_full_name()}"
            message = f"""
Bonjour,

L'enseignant {self.get_full_name()} ({self.email}) a signalé une nouvelle période d'indisponibilité :

  - Période : Du {indisponibilite.date_debut.strftime('%d/%m/%Y')} au {indisponibilite.date_fin.strftime('%d/%m/%Y')}
  - Motif : {indisponibilite.motif or 'Non spécifié'}

Vous pouvez valider ou refuser cette demande depuis le panneau d'administration.

Cordialement,
Le système de planification.
            """
            
            send_mail(
                subject=sujet,
                message=message,
                from_email=settings.DEFAULT_FROM_EMAIL, # Assurez-vous que cette variable est dans settings.py
                recipient_list=admin_emails,
                fail_silently=False # Mettre à True en production pour ne pas bloquer l'application si l'email échoue
            )
            Journal.objects.create(acteur=self, action="notification_sent", details=f"Notification envoyée à {', '.join(admin_emails)}")
        except Exception as e:
            # Journalise l'erreur si l'envoi d'email échoue pour une raison quelconque
            Journal.objects.create(acteur=self, action="notification_error", details=str(e))
            
            
def signaler_indisponibilite(self, date_debut, date_fin, motif="", notifier_admin=True):
        """Permet à un enseignant de déclarer une période d'indisponibilité."""
        if not self.is_enseignant:
            raise PermissionDenied("Seuls les enseignants peuvent signaler une indisponibilité.")

        if date_debut < timezone.now().date():
            raise ValidationError("La date de début ne peut pas être dans le passé.")
        if date_fin < date_debut:
            raise ValidationError("La date de fin doit être postérieure ou égale à la date de début.")

        chevauchement = Indisponibilite.objects.filter(
            enseignant=self, date_debut__lte=date_fin, date_fin__gte=date_debut,
            statut__in=[Indisponibilite.Statut.EN_ATTENTE, Indisponibilite.Statut.VALIDEE]
        ).exists()
        
        if chevauchement:
            raise ValidationError("Vous avez déjà une demande d'indisponibilité qui se chevauche avec cette période.")

        with transaction.atomic():
            indisponibilite = Indisponibilite.objects.create(
                enseignant=self, date_debut=date_debut, date_fin=date_fin, motif=motif,
                statut=Indisponibilite.Statut.EN_ATTENTE
            )
            Journal.objects.create(acteur=self, action="indisponibilite_demandee", details=f"Demande pour la période du {date_debut} au {date_fin}")

        if notifier_admin:
            self._notify_admin(indisponibilite) # Appel de la méthode de notification

        return indisponibilite

# Modèle pour les indisponibilités des enseignants
class Indisponibilite(models.Model):
    
    enseignement = models.ForeignKey('emploi_du_temps.Enseignement', on_delete = models.CASCADE , related_name = 'indisponibilite')
    enseignant = models.ForeignKey(User, on_delete=models.CASCADE, limit_choices_to={'role': 'enseignant'})
    detail = models.TextField()
    date_debut = models.DateField()
    date_fin = models.DateField()
    horaire = models.CharField(max_length=100, blank=True, null=True)  # Horaire du cours
    jour_semaine = models.CharField(max_length=20, blank=True, null=True)  # Jour de la semaine
    motif = models.TextField()
    created_at = models.DateTimeField(auto_now_add= True)
    updated_at = models.DateTimeField(auto_now= True )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['enseignant', 'enseignement', 'date_debut', 'horaire'],
                name='unique_indisponibilite_par_enseignement_horaire'
            )
        ]

    def __str__(self):
        return f"{self.enseignement} - {self.date_debut} - {self.horaire}"

    def clean(self):
        if self.date_fin < self.date_debut:
            raise ValidationError("La date de fin ne peut pas être antérieure à la date de début.")
        
        conflits = Indisponibilite.objects.filter(
            enseignant=self.enseignant,
            date_debut__lte=self.date_fin,
            date_fin__gte=self.date_debut,
            statut=self.Statut.VALIDEE
        ).exclude(id=self.id)
        
        if conflits.exists():
            raise ValidationError("Il y a déjà une indisponibilité validée sur cette période.")



# class Journal
class Journal(models.Model):
    acteur = models.ForeignKey('User', on_delete=models.SET_NULL, null=True)
    action = models.CharField(max_length=100)
    details = models.TextField(blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)
    def __str__(self): return f"[{self.timestamp.strftime('%Y-%m-%d %H:%M')}] {self.acteur.username} - {self.action}"


class Notification(models.Model):
    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications', limit_choices_to={'role': 'enseignant'})
    message = models.TextField()
    read = models.BooleanField(default=False)
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Notification for {self.recipient.email} at {self.timestamp}"

class EmailLog(models.Model):
    TYPE_CHOICES = (
        ('reservation', 'Reservation'),
        ('emplois', 'Emplois'),
    )
    type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    recipients = models.TextField(help_text="Emails séparés par des virgules")
    subject = models.CharField(max_length=255)
    body = models.TextField()
    status = models.CharField(max_length=50, help_text="summary status - e.g. 3/4 sent")
    created_at = models.DateTimeField(auto_now_add=True)

    def recipient_list(self):
        return [e.strip() for e in self.recipients.split(',') if e.strip()]

    def __str__(self):
        return f"{self.type} - {self.subject} - {self.created_at:%Y-%m-%d %H:%M}"
        
        
class Incident(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE,related_name='incident')
    motif = models.TextField()
    description = models.TextField()
    date = models.DateField(auto_now_add =True)
    created_at = models.DateTimeField(auto_now_add= True)
    updated_at = models.DateTimeField(auto_now= True )
    
    class Meta:
        verbose_name = 'incident'
        verbose_name_plural = 'incidents'


class JourFerie(models.Model):
    date = models.DateField(unique=True, verbose_name="Date du jour férié")
    description = models.TextField(verbose_name="Description du jour férié")
    recurrant = models.BooleanField(default=False, verbose_name="Jour férié récurrent")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Jour férié"
        verbose_name_plural = "Jours fériés"
        ordering = ['date']

    def __str__(self):
        return f"{self.description} ({self.date})"

    def is_ferie(self, check_date=None):
        """Vérifie si une date donnée est fériée"""
        if check_date is None:
            check_date = timezone.now().date()
        
        if isinstance(check_date, str):
            check_date = date.fromisoformat(check_date)
        
        if self.recurrant:
            return self.date.month == check_date.month and self.date.day == check_date.day
        else:
            return self.date == check_date

    @classmethod
    def est_date_feriee(cls, check_date):
        """Vérifie si une date donnée est fériée selon tous les jours fériés enregistrés"""
        if isinstance(check_date, str):
            check_date = date.fromisoformat(check_date)
        
        jours_non_recurrents = cls.objects.filter(
            date=check_date, 
            recurrant=False
        )
        
        jours_recurrents = cls.objects.filter(
            recurrant=True,
            date__month=check_date.month,
            date__day=check_date.day
        )
        
        return jours_non_recurrents.exists() or jours_recurrents.exists()

    @classmethod
    def get_jours_feries_annee(cls, annee):
        """Retourne tous les jours fériés pour une année donnée"""
        jours_feries = []
        
        # Jours non récurrents de l'année spécifique
        jours_non_recurrents = cls.objects.filter(
            date__year=annee,
            recurrant=False
        )
        
        # Jours récurrents
        jours_recurrents = cls.objects.filter(recurrant=True)
        
        for jf in jours_recurrents:
            try:
                date_annee = date(annee, jf.date.month, jf.date.day)
                jours_feries.append({
                    'date': date_annee,
                    'description': jf.description,
                    'recurrant': True
                })
            except ValueError:
                continue
        
        for jf in jours_non_recurrents:
            jours_feries.append({
                'date': jf.date,
                'description': jf.description,
                'recurrant': False
            })
        
        jours_feries.sort(key=lambda x: x['date'])
        return jours_feries