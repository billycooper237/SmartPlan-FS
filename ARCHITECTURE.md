# Architecture Technique - SmartPlanU Backend

## Vue d'ensemble

SmartPlanU est une application Django modulaire conçue pour la gestion d'emplois du temps universitaires avec des contraintes complexes de planification. L'architecture suit les principes de séparation des responsabilités et de modularité.

## Architecture Générale

```
┌─────────────────────────────────────────────────────────────┐
│                    Frontend (à développer)                  │
├─────────────────────────────────────────────────────────────┤
│                        API REST                             │
├─────────────────────────────────────────────────────────────┤
│                    Django Backend                           │
│  ┌─────────────┬─────────────┬─────────────┬─────────────┐  │
│  │  accounts   │emploi_temps │ reservation │  chatbot    │  │
│  │             │             │             │             │  │
│  │ dashboard   │   models    │   views     │    urls     │  │
│  └─────────────┴─────────────┴─────────────┴─────────────┘  │
├─────────────────────────────────────────────────────────────┤
│                    Base de Données                          │
│                    (SQLite/MySQL)                           │
└─────────────────────────────────────────────────────────────┘
```

## Modules Applicatifs

### 1. Module `accounts`
**Responsabilité** : Gestion des utilisateurs et authentification

**Modèles principaux** :
- `User` : Modèle utilisateur personnalisé avec rôles
- `Campus` : Gestion des campus universitaires
- `Filiere` : Filières d'études avec contraintes
- `Etudiant` : Profils étudiants
- `Enseignant` : Profils enseignants

**Fonctionnalités** :
- Authentification multi-rôles (Étudiant, Enseignant, Administrateur)
- Gestion des campus et filières
- CRUD complet pour utilisateurs

### 2. Module `emploi_du_temps`
**Responsabilité** : Gestion des cours et planification

**Modèles principaux** :
- `Cours` : Cours avec types (tronc commun, spécialité)
- `EmploiDuTemps` : Emplois du temps par filière
- `CreneauHoraire` : Créneaux avec validation des contraintes

**Fonctionnalités** :
- Création et gestion des cours
- Planification des emplois du temps
- Validation automatique des contraintes
- Détection et résolution des conflits

### 3. Module `reservation`
**Responsabilité** : Gestion des ressources et réservations

**Modèles principaux** :
- `Salle` : Salles avec capacités et types
- `Materiel` : Équipements disponibles
- `Reservation` : Réservations avec gestion des conflits
- `SalleCreneauHoraire` : Assignation salles-créneaux

**Fonctionnalités** :
- Gestion des salles et matériel
- Système de réservation
- Assignation automatique des salles
- Vérification de disponibilité

### 4. Module `chatbot`
**Responsabilité** : Assistant virtuel

**Modèles principaux** :
- `Conversation` : Conversations utilisateur-bot
- `Message` : Messages échangés
- `RequeteUtilisateur` : Requêtes spécifiques

**Fonctionnalités** :
- Interface conversationnelle
- Traitement des requêtes utilisateur
- Historique des conversations

### 5. Module `dashboard`
**Responsabilité** : Tableaux de bord et rapports

**Modèles principaux** :
- `Rapport` : Rapports générés
- `Alerte` : Alertes système
- `ActiviteRecente` : Logs d'activité

**Fonctionnalités** :
- Dashboards personnalisés par rôle
- Génération de rapports
- Système d'alertes
- Statistiques et métriques

## Gestion des Contraintes

### Architecture de Validation

```
┌─────────────────────────────────────────────────────────────┐
│                   Couche de Validation                      │
├─────────────────────────────────────────────────────────────┤
│  ┌─────────────────┬─────────────────┬─────────────────┐    │
│  │   Contraintes   │   Contraintes   │   Contraintes   │    │
│  │   Enseignants   │     Salles      │   Étudiants     │    │
│  └─────────────────┴─────────────────┴─────────────────┘    │
├─────────────────────────────────────────────────────────────┤
│                    Moteur de Règles                         │
├─────────────────────────────────────────────────────────────┤
│                   Modèles Django                            │
└─────────────────────────────────────────────────────────────┘
```

### Contraintes Implémentées

#### 1. Contraintes Enseignants
- **Unicité temporelle** : Un enseignant ne peut être dans deux endroits simultanément
- **Cohérence géographique** : Un enseignant reste sur un campus par jour
- **Validation** : Méthode `clean()` dans le modèle `CreneauHoraire`

#### 2. Contraintes Salles
- **Capacité** : Vérification effectif vs capacité salle
- **Disponibilité** : Pas de double réservation
- **Rotation** : Changement de salle par semaine
- **Validation** : Méthode `clean()` dans `SalleCreneauHoraire`

#### 3. Contraintes Étudiants
- **Minimum quotidien** : Au moins 2 cours par jour
- **Cohérence campus** : Tous les cours d'une journée sur le même campus
- **Validation** : Méthode `valider_contraintes_etudiants()` dans `EmploiDuTemps`

#### 4. Contraintes Cours
- **Tronc commun** : Éviter les coïncidences entre filières
- **Spécialité** : Petites salles, même campus
- **Validation** : Méthodes spécialisées dans les modèles

## Sécurité

### Architecture de Sécurité

```
┌─────────────────────────────────────────────────────────────┐
│                  Couche Présentation                        │
│              (Décorateurs de sécurité)                      │
├─────────────────────────────────────────────────────────────┤
│                  Couche Autorisation                        │
│                (Contrôle d'accès RBAC)                      │
├─────────────────────────────────────────────────────────────┤
│                 Couche Authentification                     │
│              (Sessions Django + API Keys)                   │
├─────────────────────────────────────────────────────────────┤
│                   Couche Validation                         │
│              (Validation des entrées)                       │
└─────────────────────────────────────────────────────────────┘
```

### Mécanismes de Sécurité

#### 1. Authentification
- **Sessions Django** : Authentification par session
- **Rôles utilisateur** : ETUDIANT, ENSEIGNANT, ADMINISTRATEUR
- **Décorateurs personnalisés** : `@admin_required`, `@enseignant_or_admin_required`

#### 2. Autorisation
- **Contrôle d'accès** : Basé sur les rôles utilisateur
- **Permissions granulaires** : Par vue et par objet
- **Filtrage des données** : Selon le rôle et les permissions

#### 3. Validation
- **Validation des entrées** : Fonction `validate_input_data()`
- **Sanitisation** : Nettoyage des données utilisateur
- **Limites** : Taille des fichiers, longueur des chaînes

#### 4. Protection
- **CSRF** : Protection activée
- **XSS** : Headers de sécurité
- **CORS** : Configuration pour API
- **Logs de sécurité** : Traçabilité des accès

## API REST

### Architecture API

```
┌─────────────────────────────────────────────────────────────┐
│                    Client Frontend                          │
├─────────────────────────────────────────────────────────────┤
│                   Couche CORS                               │
├─────────────────────────────────────────────────────────────┤
│                Django REST Framework                        │
│  ┌─────────────┬─────────────┬─────────────┬─────────────┐  │
│  │Serializers  │ ViewSets    │ Permissions │ Throttling  │  │
│  └─────────────┴─────────────┴─────────────┴─────────────┘  │
├─────────────────────────────────────────────────────────────┤
│                    Vues Django                              │
├─────────────────────────────────────────────────────────────┤
│                   Modèles Django                            │
└─────────────────────────────────────────────────────────────┘
```

### Endpoints Principaux

#### 1. Authentification
- `POST /accounts/login/{role}/` : Connexion par rôle
- `POST /accounts/logout/` : Déconnexion

#### 2. Gestion Académique
- `GET|POST /emploi-du-temps/cours/` : CRUD cours
- `GET|POST /emploi-du-temps/emplois/` : CRUD emplois du temps

#### 3. Gestion Ressources
- `GET|POST /reservations/salles/` : CRUD salles
- `GET|POST /reservations/reservations/` : CRUD réservations

#### 4. API Spécialisées
- `POST /api/v1/emploi-du-temps/api/verifier-conflits/` : Vérification conflits
- `GET /api/v1/reservations/api/salles-disponibles-creneau/` : Salles disponibles

## Base de Données

### Schéma Relationnel

```
Users (User)
├── Etudiants (Etudiant)
├── Enseignants (Enseignant)
└── Campus (Campus)
    └── Filieres (Filiere)
        ├── Cours (Cours)
        └── EmploisDuTemps (EmploiDuTemps)
            └── CreneauxHoraires (CreneauHoraire)
                └── SallesCreneauxHoraires (SalleCreneauHoraire)
                    └── Salles (Salle)
                        └── Reservations (Reservation)
```

### Relations Principales

#### 1. Utilisateurs
- `User` 1:1 `Etudiant|Enseignant`
- `Campus` 1:N `Filiere`
- `Filiere` 1:N `Etudiant`

#### 2. Académique
- `Filiere` 1:N `Cours`
- `Filiere` 1:N `EmploiDuTemps`
- `EmploiDuTemps` 1:N `CreneauHoraire`
- `Cours` 1:N `CreneauHoraire`
- `Enseignant` 1:N `CreneauHoraire`

#### 3. Ressources
- `Campus` 1:N `Salle`
- `Salle` 1:N `Reservation`
- `Salle` N:M `CreneauHoraire` (via `SalleCreneauHoraire`)

## Performance et Optimisation

### Stratégies d'Optimisation

#### 1. Base de Données
- **Index** : Sur les clés étrangères et champs de recherche
- **Select Related** : Optimisation des requêtes avec jointures
- **Prefetch Related** : Optimisation des relations Many-to-Many

#### 2. Cache
- **Cache de session** : Données utilisateur fréquentes
- **Cache de requêtes** : Résultats de recherche
- **Cache de templates** : Rendu des pages

#### 3. API
- **Pagination** : Limitation des résultats (20 par page)
- **Throttling** : Limitation du taux de requêtes
- **Compression** : Compression des réponses JSON

## Monitoring et Logs

### Architecture de Logging

```
┌─────────────────────────────────────────────────────────────┐
│                   Application                               │
├─────────────────────────────────────────────────────────────┤
│                  Logger Django                              │
│  ┌─────────────┬─────────────┬─────────────┬─────────────┐  │
│  │   General   │  Security   │   Errors    │   Debug     │  │
│  └─────────────┴─────────────┴─────────────┴─────────────┘  │
├─────────────────────────────────────────────────────────────┤
│                   Fichiers de Logs                          │
│              (smartplanu.log, security.log)                 │
└─────────────────────────────────────────────────────────────┘
```

### Types de Logs

#### 1. Logs Applicatifs
- **INFO** : Opérations normales (création, modification, suppression)
- **WARNING** : Situations anormales mais gérées
- **ERROR** : Erreurs système et exceptions

#### 2. Logs de Sécurité
- **Tentatives d'accès non autorisé**
- **Échecs d'authentification**
- **Modifications de données sensibles**

#### 3. Logs de Performance
- **Requêtes lentes**
- **Utilisation mémoire**
- **Temps de réponse API**

## Déploiement

### Architecture de Déploiement

```
┌─────────────────────────────────────────────────────────────┐
│                   Load Balancer                             │
├─────────────────────────────────────────────────────────────┤
│                   Reverse Proxy                             │
│                     (Nginx)                                 │
├─────────────────────────────────────────────────────────────┤
│                  Application Server                         │
│                   (Gunicorn)                                │
├─────────────────────────────────────────────────────────────┤
│                   Django Application                        │
├─────────────────────────────────────────────────────────────┤
│                   Database Server                           │
│                (PostgreSQL/MySQL)                           │
└─────────────────────────────────────────────────────────────┘
```

### Environnements

#### 1. Développement
- **Base de données** : SQLite
- **Debug** : Activé
- **Cache** : Dummy cache
- **Logs** : Console + fichier

#### 2. Test
- **Base de données** : SQLite en mémoire
- **Debug** : Activé
- **Cache** : Local memory
- **Logs** : Fichier uniquement

#### 3. Production
- **Base de données** : PostgreSQL/MySQL
- **Debug** : Désactivé
- **Cache** : Redis/Memcached
- **Logs** : Fichier + monitoring externe
- **HTTPS** : Obligatoire
- **Sécurité** : Headers renforcés

## Évolutivité

### Axes d'Amélioration

#### 1. Fonctionnalités
- **Planification automatique** : Algorithmes d'optimisation
- **Notifications** : Système de notifications push
- **Mobile** : API pour applications mobiles
- **Intégrations** : Systèmes externes (LMS, ERP)

#### 2. Performance
- **Microservices** : Décomposition en services
- **Cache distribué** : Redis cluster
- **Base de données** : Sharding, réplication
- **CDN** : Distribution de contenu

#### 3. Sécurité
- **OAuth2** : Authentification externe
- **JWT** : Tokens stateless
- **Audit** : Traçabilité complète
- **Chiffrement** : Données sensibles

## Maintenance

### Procédures de Maintenance

#### 1. Sauvegardes
- **Base de données** : Sauvegarde quotidienne
- **Fichiers** : Sauvegarde des médias
- **Configuration** : Versioning des configs

#### 2. Mises à jour
- **Dépendances** : Mise à jour sécurisée
- **Django** : Migration de version
- **Système** : Patches de sécurité

#### 3. Monitoring
- **Santé application** : Endpoint `/api/health/`
- **Métriques** : CPU, mémoire, disque
- **Alertes** : Seuils configurables

---

Cette architecture garantit la scalabilité, la sécurité et la maintenabilité de l'application SmartPlanU tout en respectant les contraintes complexes de planification universitaire.

