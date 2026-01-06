# SmartPlanU - Backend Django

## Description

SmartPlanU est une application Django pour la gestion d'emplois du temps universitaires avec gestion avancée des contraintes de planification. Le système permet de gérer les cours, salles, enseignants, étudiants et emplois du temps tout en respectant les contraintes complexes de planification académique.

## Fonctionnalités Principales

### 🎓 Gestion des Utilisateurs
- **Étudiants** : Consultation des emplois du temps, réservations
- **Enseignants** : Gestion des cours, consultation des plannings, réservations
- **Administrateurs** : Gestion complète du système

### 📚 Gestion Académique
- **Campus** : Gestion multi-campus (Logbessou, Ndogbong, Ange Raphaël)
- **Filières** : Filières classiques et professionnelles
- **Cours** : Cours de tronc commun et de spécialité
- **Emplois du temps** : Planification par semestre et niveau

### 🏢 Gestion des Ressources
- **Salles** : Différents types (amphithéâtre, salle de cours, laboratoire, complexe)
- **Matériel** : Gestion des équipements
- **Réservations** : Système de réservation avec gestion des conflits

### 🤖 Fonctionnalités Avancées
- **Chatbot** : Assistant virtuel pour les utilisateurs
- **Dashboard** : Tableaux de bord personnalisés par rôle
- **API REST** : Interface programmable complète

## Contraintes de Planification Gérées

### ⚠️ Contraintes Enseignants
- Un enseignant ne peut être programmé au même moment dans deux salles différentes
- Un enseignant ne peut être programmé dans différents campus dans une journée

### 🏫 Contraintes Salles
- Les salles sont programmées selon les effectifs de chaque niveau
- Une salle ne peut être programmée pour deux cours différents aux mêmes heures
- Rotation des salles chaque semaine selon les campus

### 👥 Contraintes Étudiants
- Un étudiant doit avoir au moins deux cours en une journée
- Tous les cours d'une journée doivent être dans le même campus

### 📖 Contraintes Cours
- **Tronc commun** : Si cours de tronc commun, le reste des cours doit être dans le même campus
- **Spécialité** : Cours programmés dans des petites salles, reste des cours au même campus
- Éviter les coïncidences entre filières pour les cours de tronc commun

### ⏰ Contraintes Temporelles
- Vérification des découpages d'heures
- Respect des heures d'ouverture (7h00 - 18h00)
- Durée minimale des créneaux : 60 minutes

## Installation

### Prérequis
- Python 3.11+
- pip
- SQLite (par défaut) ou MySQL/PostgreSQL

### Étapes d'installation

1. **Cloner le projet**
```bash
cd /path/to/your/projects
cp -r /home/ubuntu/smartplanu ./
cd smartplanu
```

2. **Installer les dépendances**
```bash
pip install -r requirements.txt
```

3. **Configuration de la base de données**
```bash
python manage.py makemigrations
python manage.py migrate
```

4. **Créer un superutilisateur**
```bash
python manage.py createsuperuser
```

5. **Lancer le serveur de développement**
```bash
python manage.py runserver
```

L'application sera accessible à l'adresse : http://127.0.0.1:8000/

## Configuration

### Variables d'environnement (optionnelles)

Créer un fichier `.env` à la racine du projet :

```env
SECRET_KEY=your-secret-key-here
DEBUG=True
EMAIL_HOST_USER=your-email@gmail.com
EMAIL_HOST_PASSWORD=your-app-password
OPENAI_API_KEY=your-openai-key
GOOGLE_MAPS_API_KEY=your-google-maps-key
```

### Configuration de production

Pour la production, modifier les paramètres dans `settings.py` :
- `DEBUG = False`
- Configurer `ALLOWED_HOSTS`
- Configurer une base de données de production
- Configurer les emails SMTP

## Structure du Projet

```
smartplanu/
├── accounts/           # Gestion des utilisateurs et authentification
├── emploi_du_temps/    # Gestion des cours et emplois du temps
├── reservation/        # Gestion des salles et réservations
├── chatbot/           # Assistant virtuel
├── dashboard/         # Tableaux de bord
├── smartplanu/        # Configuration principale
├── logs/              # Fichiers de logs
├── media/             # Fichiers uploadés
├── manage.py          # Script de gestion Django
└── requirements.txt   # Dépendances Python
```

## API REST

### Authentification
L'API utilise l'authentification par session Django. Les endpoints principaux :

- `POST /accounts/login/admin/` - Connexion administrateur
- `POST /accounts/login/enseignant/` - Connexion enseignant
- `POST /accounts/login/etudiant/` - Connexion étudiant
- `POST /accounts/logout/` - Déconnexion

### Endpoints principaux

#### Gestion des cours
- `GET /emploi-du-temps/cours/` - Liste des cours
- `POST /emploi-du-temps/cours/create/` - Créer un cours
- `PUT /emploi-du-temps/cours/{id}/update/` - Modifier un cours
- `DELETE /emploi-du-temps/cours/{id}/delete/` - Supprimer un cours

#### Gestion des salles
- `GET /reservations/salles/` - Liste des salles
- `POST /reservations/salles/create/` - Créer une salle
- `PUT /reservations/salles/{id}/update/` - Modifier une salle
- `DELETE /reservations/salles/{id}/delete/` - Supprimer une salle

#### Gestion des emplois du temps
- `GET /emploi-du-temps/emplois/` - Liste des emplois du temps
- `POST /emploi-du-temps/emplois/create/` - Créer un emploi du temps

### API de vérification des contraintes
- `POST /api/v1/emploi-du-temps/api/verifier-conflits/` - Vérifier les conflits
- `GET /api/v1/reservations/api/salles-disponibles-creneau/` - Salles disponibles

## Modèles de Données

### Utilisateurs
- **User** : Modèle utilisateur personnalisé avec rôles
- **Etudiant** : Profil étudiant avec matricule et filière
- **Enseignant** : Profil enseignant avec spécialités

### Académique
- **Campus** : Campus universitaires
- **Filiere** : Filières d'études avec types et effectifs
- **Cours** : Cours avec types (tronc commun, spécialité)
- **EmploiDuTemps** : Emplois du temps par filière et niveau
- **CreneauHoraire** : Créneaux de cours avec contraintes

### Ressources
- **Salle** : Salles avec capacités et types
- **Materiel** : Équipements disponibles
- **Reservation** : Réservations avec gestion des conflits
- **SalleCreneauHoraire** : Assignation salles-créneaux

## Sécurité

### Authentification et autorisation
- Authentification par session Django
- Contrôle d'accès basé sur les rôles (RBAC)
- Décorateurs de sécurité personnalisés
- Validation des permissions par vue

### Protection des données
- Validation des entrées utilisateur
- Protection CSRF activée
- Headers de sécurité configurés
- Logs de sécurité

### Configuration CORS
- CORS configuré pour les API
- Origines autorisées configurables
- Support des requêtes cross-origin

## Logs et Monitoring

### Fichiers de logs
- `logs/smartplanu.log` : Logs généraux de l'application
- `logs/security.log` : Logs de sécurité

### Niveaux de logs
- **INFO** : Opérations normales
- **WARNING** : Tentatives d'accès non autorisé
- **ERROR** : Erreurs système

## Tests

### Lancer les tests
```bash
python manage.py test
```

### Tests de validation des contraintes
```bash
python manage.py test emploi_du_temps.tests
python manage.py test reservation.tests
```

## Déploiement

### Préparation pour la production
1. Configurer les variables d'environnement
2. Collecter les fichiers statiques : `python manage.py collectstatic`
3. Configurer un serveur web (Nginx + Gunicorn)
4. Configurer une base de données de production
5. Configurer les sauvegardes

### Docker (optionnel)
Un Dockerfile peut être créé pour faciliter le déploiement :

```dockerfile
FROM python:3.11
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
EXPOSE 8000
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
```

## Maintenance

### Commandes utiles
```bash
# Vérifier la configuration
python manage.py check

# Créer des migrations
python manage.py makemigrations

# Appliquer les migrations
python manage.py migrate

# Créer un superutilisateur
python manage.py createsuperuser

# Collecter les fichiers statiques
python manage.py collectstatic
```

### Sauvegarde de la base de données
```bash
# SQLite
cp db.sqlite3 backup_$(date +%Y%m%d_%H%M%S).sqlite3

# PostgreSQL
pg_dump smartplanu > backup_$(date +%Y%m%d_%H%M%S).sql
```

## Support et Contribution

### Signaler un bug
1. Vérifier les logs dans le répertoire `logs/`
2. Reproduire le problème en mode DEBUG
3. Documenter les étapes de reproduction

### Développement
1. Respecter les conventions de code Django
2. Ajouter des tests pour les nouvelles fonctionnalités
3. Documenter les changements dans le README

## Licence

Ce projet est développé pour SmartPlanU. Tous droits réservés.

## Contact

Pour toute question ou support technique, contacter l'équipe de développement SmartPlanU.

---

**Version** : 1.0.0  
**Dernière mise à jour** : Janvier 2025  
**Compatibilité** : Django 5.2, Python 3.11+

