# smartplanu_tools.py
import logging
from typing import List, Dict, Any
from django.db.models import Q
from langchain_core.tools import Tool
from django.utils import timezone
from datetime import datetime, date, timedelta
from accounts.models import User, Filiere
from reservation.models import Salle, Materiel, Reservation
from emploi_du_temps.models import Enseignement, Emplois, UniteEnseignement, Campus
from accounts.models import Indisponibilite, Notification
from collections import defaultdict

logger = logging.getLogger(__name__)

def formater_horaire_affichage(horaire):
    """Formate l'horaire pour l'affichage"""
    if not horaire:
        return "??:??"
    
    try:
        if isinstance(horaire, datetime.time):
            heure_debut_obj = horaire
        else:
            horaire_str = str(horaire)
            if len(horaire_str) > 5:
                heure_debut_obj = datetime.strptime(horaire_str, '%H:%M:%S').time()
            else:
                heure_debut_obj = datetime.strptime(horaire_str, '%H:%M').time()
        
        return heure_debut_obj.strftime('%Hh%M')
    except (ValueError, TypeError):
        return str(horaire)

def get_emploi_temps_response(user_role, user, message_lower):
    """Réponse détaillée pour les emplois du temps avec format structuré par colonnes (jours)"""
    from emploi_du_temps.models import Emplois, Enseignement
    import re
    
    today = timezone.now().date()
    
    JOURS_SEMAINE = {
        0: 'Lundi', 1: 'Mardi', 2: 'Mercredi', 3: 'Jeudi', 
        4: 'Vendredi', 5: 'Samedi', 6: 'Dimanche'
    }
    JOURS_SEMAINE_MAP = {
        'lundi': 0, 'mardi': 1, 'mercredi': 2, 'jeudi': 3,
        'vendredi': 4, 'samedi': 5, 'dimanche': 6
    }

    # 1. Déterminer le queryset de base en fonction du rôle
    base_emplois = None
    header_info = {}
    is_admin_filiere_search = False

    if user_role == "étudiant" and hasattr(user, 'filiere') and user.filiere:
        base_emplois = Emplois.objects.filter(filiere=user.filiere)
        header_info = {
            "type": "Filière",
            "nom": user.filiere.nom,
            "details": f"Filière: {user.filiere.nom} ({user.filiere.niveau})\nCycle: {user.filiere.cycle}"
        }
    elif user_role == "enseignant":
        enseignements = Enseignement.objects.filter(enseignant_responsable=user)
        base_emplois = Emplois.objects.filter(enseignement__in=enseignements)
        header_info = {
            "type": "Enseignant",
            "nom": user.get_full_name(),
            "details": f"Enseignant: {user.get_full_name()}"
        }
    elif user_role == "administrateur":
        base_emplois = Emplois.objects.all()
        header_info = {"type": "Administrateur", "nom": "Global", "details": "Vue Administrateur"}
        # Pour admin, on peut chercher par filière ou enseignant
        filiere_pattern = re.search(r'filière\s+([a-zA-Z0-9\s\-]+)', message_lower, re.IGNORECASE)
        enseignant_pattern = re.search(r'(?:pr\.?|professeur|enseignant|mr|mme|m\.|mlle)\s+([a-zA-Z\d\s\-]+)', message_lower, re.IGNORECASE)

        if filiere_pattern:
            nom_filiere = filiere_pattern.group(1).strip()
            try:
                filiere = Filiere.objects.get(nom__iexact=nom_filiere)
                base_emplois = Emplois.objects.filter(filiere=filiere)
                header_info["nom"] = filiere.nom
                header_info["details"] = f"Filière: {filiere.nom} ({filiere.niveau})\nCycle: {filiere.cycle}"
                is_admin_filiere_search = True
            except Filiere.DoesNotExist:
                return f"❌ Filière '{nom_filiere}' non trouvée."
            except Filiere.MultipleObjectsReturned:
                return f"❌ Plusieurs filières correspondent à '{nom_filiere}'. Soyez plus spécifique."
        elif enseignant_pattern:
            nom_enseignant = enseignant_pattern.group(1).strip()
            enseignants_trouves = User.objects.filter(
                Q(first_name__icontains=nom_enseignant.split()[0]) | 
                Q(last_name__icontains=nom_enseignant.split()[-1]) |
                Q(last_name__icontains=nom_enseignant) |
                Q(first_name__icontains=nom_enseignant),
                role='enseignant'
            )
            if enseignants_trouves.exists():
                enseignant = enseignants_trouves.first()
                enseignements = Enseignement.objects.filter(enseignant_responsable=enseignant)
                base_emplois = Emplois.objects.filter(enseignement__in=enseignements)
                header_info["nom"] = enseignant.get_full_name()
                header_info["details"] = f"Enseignant: {enseignant.get_full_name()}"
            else:
                return f"❌ Aucun enseignant trouvé avec le nom '{nom_enseignant}'"
    else:
        return "🔒 Veuillez vous connecter pour accéder aux emplois du temps."

    emplois = base_emplois.select_related(
        'enseignement__ue', 'salle__campus', 'filiere'
    ).prefetch_related('enseignement__enseignant_responsable')

    # 2. Parser la période et filtrer
    periode = "COMPLET"
    semaine_trouvee = False
    target_date_for_day = None
    week_start, week_end = None, None
    is_filtered = False

    if "demain" in message_lower:
        target_date_for_day = today + timedelta(days=1)
        periode = f"DEMAIN - {target_date_for_day.strftime('%d/%m/%Y')}"
        is_filtered = True
    elif "aujourd'hui" in message_lower:
        target_date_for_day = today
        periode = f"AUJOURD'HUI - {today.strftime('%d/%m/%Y')}"
        is_filtered = True
    elif "semaine" in message_lower:
        if "semaine prochaine" in message_lower:
            week_start = today + timedelta(days=(7 - today.weekday()))
        else:
            week_start = today - timedelta(days=today.weekday())
        week_end = week_start + timedelta(days=6)
        emplois = emplois.filter(date_debut__lte=week_end, date_fin__gte=week_start)
        periode = f"SEMAINE DU {week_start.strftime('%d/%m/%Y')} AU {week_end.strftime('%d/%m/%Y')}"
        semaine_trouvee = True
        is_filtered = True
    else:
        jour_specifique = None
        for day_name, day_num in JOURS_SEMAINE_MAP.items():
            if day_name in message_lower:
                today_weekday = today.weekday()
                days_ahead = day_num - today_weekday
                if "semaine prochaine" in message_lower or "prochaine" in message_lower:
                    days_ahead += 7
                if days_ahead < 0:
                    days_ahead += 7
                jour_specifique = day_num
                target_date_for_day = today + timedelta(days=days_ahead)
                periode = f"POUR {day_name.upper()} {target_date_for_day.strftime('%d/%m/%Y')}"
                is_filtered = True
                break
        
        if not jour_specifique:
            date_pattern = re.search(r'(\d{1,2}[/-]\d{1,2}[/-]\d{4})', message_lower)
            if date_pattern:
                date_str = date_pattern.group(1)
                try:
                    target_date_for_day = datetime.strptime(date_str, '%d/%m/%Y').date() if '/' in date_str else datetime.strptime(date_str, '%d-%m-%Y').date()
                    jour_nom = JOURS_SEMAINE.get(target_date_for_day.weekday(), target_date_for_day.strftime('%A'))
                    periode = f"POUR {jour_nom.upper()} {target_date_for_day.strftime('%d/%m/%Y')}"
                    is_filtered = True
                except ValueError:
                    pass

    if target_date_for_day:
        jour_index_filter = target_date_for_day.weekday()
        emplois = emplois.filter(
            jour_index=jour_index_filter,
            date_debut__lte=target_date_for_day,
            date_fin__gte=target_date_for_day
        )

    if not is_filtered and user_role == 'administrateur' and not is_admin_filiere_search:
        total_emplois = Emplois.objects.count()
        total_salles = Salle.objects.count()
        salles_utilisees = Emplois.objects.values('salle').distinct().count()
        filieres_actives = Emplois.objects.values('filiere').distinct().count()
        
        return f"""
📊 TABLEAU DE BORD EMPLOIS DU TEMPS
{'='*50}

👨‍💼 Vue Administrateur
📅 Date : {today.strftime('%d/%m/%Y')}

📈 STATISTIQUES GLOBALES :
├─ Total cours planifiés : {total_emplois}
├─ Salles utilisées : {salles_utilisees}/{total_salles}
├─ Filières actives : {filieres_actives}
└─ Taux d'utilisation salles : {(salles_utilisees/total_salles*100) if total_salles > 0 else 0:.1f}%

🎯 COMMANDES DISPONIBLES :
├─ "Emploi du temps de [nom enseignant]"
├─ "Emploi du temps de la filière [nom filière]"
└─ "Emploi du temps aujourd'hui / semaine prochaine / etc."
"""

    count = emplois.count()
    if count == 0:
        return f"❌ Aucun cours trouvé pour {header_info['nom']} pour la période: {periode.lower()}"

    response = f"""
📅 EMPLOI DU TEMPS - {header_info['nom'].upper()}
{'='*50}

{header_info['details']}
📊 Nombre de cours: {count}
⏰ Période: {periode}
"""

    # Affichage par liste (pour "par jour" ou "complet")
    emplois_par_periode = defaultdict(list)
    for e in emplois.order_by('date_debut', 'jour_index', 'horaire'):
        periode_key = f"Du {e.date_debut.strftime('%d/%m/%Y')} au {e.date_fin.strftime('%d/%m/%Y')}"
        emplois_par_periode[periode_key].append(e)

    for p_key, p_emplois in emplois_par_periode.items():
        if not semaine_trouvee and not target_date_for_day:
             response += f"\n--- Période: {p_key} ---\n"

        emplois_par_jour = defaultdict(list)
        for e in p_emplois:
            emplois_par_jour[e.jour_index].append(e)

        for jour_idx in sorted(emplois_par_jour.keys()):
            jour_nom = JOURS_SEMAINE.get(jour_idx, f"Jour {jour_idx}")
            cours_du_jour = emplois_par_jour[jour_idx]
            
            if target_date_for_day and jour_idx != target_date_for_day.weekday():
                continue

            response += f"\n📌 {jour_nom.upper()} ({len(cours_du_jour)} cours)\n"
            
            for e in sorted(cours_du_jour, key=lambda x: (x.horaire or datetime.min.time())):
                ue_code = e.enseignement.ue.code if e.enseignement and e.enseignement.ue else "???"
                ue_nom = e.enseignement.ue.denomination if e.enseignement and e.enseignement.ue else "Cours"
                
                enseignants_list = [ens.get_full_name() for ens in e.enseignement.enseignant_responsable.all() if ens.get_full_name().strip().lower() not in ['nan nan', 'nan']]
                enseignants_str = ", ".join(enseignants_list) if enseignants_list else "N/A"
                
                salle_nom = e.salle.nom if e.salle else "N/A"
                campus_nom = e.salle.campus.nom if e.salle and e.salle.campus else "N/A"
                
                horaire_val = e.horaire
                horaire_complet = "??:??"
                if horaire_val:
                    try:
                        heure_debut_obj = horaire_val if isinstance(horaire_val, datetime.time) else datetime.strptime(str(horaire_val), '%H:%M').time()
                        duree = e.duree_creneau if e.duree_creneau else 2.0
                        heure_fin_obj = (datetime.combine(date.today(), heure_debut_obj) + timedelta(hours=duree)).time()
                        horaire_complet = f"{heure_debut_obj.strftime('%Hh%M')} - {heure_fin_obj.strftime('%Hh%M')}"
                    except (ValueError, TypeError):
                        horaire_complet = str(horaire_val)
                
                filiere_info = f"\n    📚 Filière: {e.filiere.nom}" if user_role != 'étudiant' and e.filiere else ''

                response += f"""
🕒 {horaire_complet}: {ue_code} - {ue_nom}{filiere_info}
    👨‍🏫 Enseignant: {enseignants_str}
    🏫 Salle: {salle_nom} - {campus_nom}
    📖 Semestre: {e.semestre}
"""
    return response

def get_reservations_response(user_role, user, message_lower=None):
    """Réponse détaillée pour les réservations avec filtres par date et semaine"""
    from reservation.models import Reservation
    
    today = timezone.now().date()
    current_time = timezone.now().strftime('%H:%M')
    
    # Jours de la semaine en français
    JOURS_SEMAINE = {
        0: 'Lundi', 1: 'Mardi', 2: 'Mercredi', 3: 'Jeudi', 
        4: 'Vendredi', 5: 'Samedi', 6: 'Dimanche'
    }
    JOURS_SEMAINE_MAP = {
        'lundi': 0, 'mardi': 1, 'mercredi': 2, 'jeudi': 3,
        'vendredi': 4, 'samedi': 5, 'dimanche': 6
    }
    
    # ========== ÉTUDIANT ==========
    if user_role == "étudiant" and hasattr(user, 'filiere'):
        reservations = Reservation.objects.filter(
            cours__filiere=user.filiere
        ).select_related(
            'cours', 'salle__campus', 'enseignant', 'confirmed_by'
        ).prefetch_related('materiels_reserves')
        
        # Déterminer la période demandée
        periode = "TOUTES LES RÉSERVATIONS"
        semaine_trouvee = False
        jour_specifique = None
        date_specifique = None
        
        if message_lower:
            if "aujourd'hui" in message_lower:
                date_specifique = today
                reservations = reservations.filter(date_reservation=today)
                periode = "AUJOURD'HUI"
            elif "demain" in message_lower:
                date_specifique = today + timedelta(days=1)
                reservations = reservations.filter(date_reservation=date_specifique)
                periode = "DEMAIN"
            elif "semaine" in message_lower:
                if "semaine prochaine" in message_lower:
                    week_start = today + timedelta(days=(7 - today.weekday()))
                else:
                    week_start = today - timedelta(days=today.weekday())
                week_end = week_start + timedelta(days=6)
                reservations = reservations.filter(date_reservation__range=[week_start, week_end])
                periode = f"SEMAINE DU {week_start.strftime('%d/%m/%Y')} AU {week_end.strftime('%d/%m/%Y')}"
                semaine_trouvee = True
            else:
                # Recherche par jour spécifique
                for day_name, day_num in JOURS_SEMAINE_MAP.items():
                    if day_name in message_lower:
                        today_weekday = today.weekday()
                        days_ahead = day_num - today_weekday
                        
                        if "semaine prochaine" in message_lower or "prochaine" in message_lower:
                            days_ahead += 7
                        
                        if days_ahead < 0:
                            days_ahead += 7
                        
                        jour_specifique = day_num
                        target_date = today + timedelta(days=days_ahead)
                        reservations = reservations.filter(date_reservation=target_date)
                        periode = f"POUR {day_name.upper()} {target_date.strftime('%d/%m/%Y')}"
                        break
                
                # Recherche par date spécifique
                if not jour_specifique:
                    import re
                    date_pattern = re.search(r'(\d{1,2}[/-]\d{1,2}[/-]\d{4})', message_lower)
                    if date_pattern:
                        date_str = date_pattern.group(1)
                        try:
                            if '/' in date_str:
                                date_specifique = datetime.strptime(date_str, '%d/%m/%Y').date()
                            else:
                                date_specifique = datetime.strptime(date_str, '%d-%m-%Y').date()
                            reservations = reservations.filter(date_reservation=date_specifique)
                            jour_nom = JOURS_SEMAINE.get(date_specifique.weekday(), date_specifique.strftime('%A'))
                            periode = f"POUR {jour_nom.upper()} {date_specifique.strftime('%d/%m/%Y')}"
                        except ValueError:
                            pass
        
        count = reservations.count()
        
        if count > 0:
            confirmed = reservations.filter(statut=True).count()
            pending = count - confirmed
            
            response = f"""
📋 RÉSERVATIONS DE VOTRE FILIÈRE - {periode}
{'='*50}

🎓 Filière : {user.filiere.nom} ({user.filiere.niveau})
📚 Cycle : {user.filiere.cycle}
👥 Effectif : {user.filiere.nombre_etudiants} étudiants

📊 STATISTIQUES :
├─ Total réservations : {count}
├─ ✅ Confirmées : {confirmed} ({confirmed/count*100:.1f}%)
└─ ⏳ En attente : {pending} ({pending/count*100:.1f}%)
"""
            
            # Grouper par date
            resas_par_date = defaultdict(list)
            for resa in reservations.order_by('date_reservation', 'heure_debut'):
                resas_par_date[resa.date_reservation].append(resa)
            
            for date_resa in sorted(resas_par_date.keys()):
                jour_nom = JOURS_SEMAINE.get(date_resa.weekday(), date_resa.strftime('%A'))
                response += f"\n📅 {jour_nom.upper()} {date_resa.strftime('%d/%m/%Y')}\n"
                
                for resa in sorted(resas_par_date[date_resa], key=lambda x: x.heure_debut):
                    heure_debut = resa.heure_debut.strftime('%H:%M') if resa.heure_debut else "??:??"
                    heure_fin = resa.heure_fin.strftime('%H:%M') if resa.heure_fin else "??:??"
                    salle_nom = resa.salle.nom if resa.salle else "Salle non précisée"
                    campus_nom = resa.salle.campus.nom if resa.salle and resa.salle.campus else "Campus non précisé"
                    cours_code = resa.cours.code if resa.cours else "???"
                    cours_nom = resa.cours.denomination if resa.cours else "Cours"
                    enseignant = resa.enseignant.get_full_name() if resa.enseignant else "Enseignant non spécifié"
                    
                    # Statut
                    if resa.statut:
                        validateur = resa.confirmed_by.get_full_name() if resa.confirmed_by else "Administration"
                        date_valid = resa.confirmation_date.strftime('%d/%m à %H:%M') if resa.confirmation_date else "date inconnue"
                        statut_str = f"✅ CONFIRMÉE (par {validateur} le {date_valid})"
                    else:
                        statut_str = "⏳ EN ATTENTE DE VALIDATION"
                    
                    # Matériels
                    materiels = resa.materiels_reserves.all()
                    if materiels.exists():
                        materiels_list = []
                        for m in materiels:
                            materiels_list.append(f"{m.nom} ({m.reference})")
                        materiels_str = ", ".join(materiels_list)
                        type_resa = "Réservation conjointe (salle + matériel)"
                    else:
                        materiels_str = "Aucun matériel réservé"
                        type_resa = "Réservation de salle"
                    
                    response += f"""
📖 {cours_code} - {cours_nom}
├─ 👨‍🏫 Enseignant : {enseignant}
├─ 🏫 Salle : {salle_nom} - {campus_nom}
├─ 🕒 Horaires : {heure_debut} - {heure_fin}
├─ 🛠️ Matériel : {materiels_str}
├─ 📝 Type : {type_resa}
└─ {statut_str}
"""
                response += "─" * 50 + "\n"
            
            return response
        
        return f"❌ Aucune réservation trouvée pour votre filière {periode.lower()}"
    
    # ========== ENSEIGNANT ========== 
    elif user_role == "enseignant":
        reservations = Reservation.objects.filter(
            enseignant=user
        ).select_related(
            'cours', 'salle__campus', 'confirmed_by'
        ).prefetch_related('materiels_reserves')
        
        # Déterminer la période demandée
        periode = "TOUTES VOS RÉSERVATIONS"
        semaine_trouvee = False
        jour_specifique = None
        date_specifique = None
        
        if message_lower:
            if "aujourd'hui" in message_lower:
                date_specifique = today
                reservations = reservations.filter(date_reservation=today)
                periode = "AUJOURD'HUI"
            elif "demain" in message_lower:
                date_specifique = today + timedelta(days=1)
                reservations = reservations.filter(date_reservation=date_specifique)
                periode = "DEMAIN"
            elif "semaine" in message_lower:
                if "semaine prochaine" in message_lower:
                    week_start = today + timedelta(days=(7 - today.weekday()))
                else:
                    week_start = today - timedelta(days=today.weekday())
                week_end = week_start + timedelta(days=6)
                reservations = reservations.filter(date_reservation__range=[week_start, week_end])
                periode = f"SEMAINE DU {week_start.strftime('%d/%m/%Y')} AU {week_end.strftime('%d/%m/%Y')}"
                semaine_trouvee = True
            else:
                # Recherche par jour spécifique
                for day_name, day_num in JOURS_SEMAINE_MAP.items():
                    if day_name in message_lower:
                        today_weekday = today.weekday()
                        days_ahead = day_num - today_weekday
                        
                        if "semaine prochaine" in message_lower or "prochaine" in message_lower:
                            days_ahead += 7
                        
                        if days_ahead < 0:
                            days_ahead += 7
                        
                        jour_specifique = day_num
                        target_date = today + timedelta(days=days_ahead)
                        reservations = reservations.filter(date_reservation=target_date)
                        periode = f"POUR {day_name.upper()} {target_date.strftime('%d/%m/%Y')}"
                        break
                
                # Recherche par date spécifique
                if not jour_specifique:
                    import re
                    date_pattern = re.search(r'(\d{1,2}[/-]\d{1,2}[/-]\d{4})', message_lower)
                    if date_pattern:
                        date_str = date_pattern.group(1)
                        try:
                            if '/' in date_str:
                                date_specifique = datetime.strptime(date_str, '%d/%m/%Y').date()
                            else:
                                date_specifique = datetime.strptime(date_str, '%d-%m-%Y').date()
                            reservations = reservations.filter(date_reservation=date_specifique)
                            jour_nom = JOURS_SEMAINE.get(date_specifique.weekday(), date_specifique.strftime('%A'))
                            periode = f"POUR {jour_nom.upper()} {date_specifique.strftime('%d/%m/%Y')}"
                        except ValueError:
                            pass
        
        count = reservations.count()
        
        if count > 0:
            confirmed = reservations.filter(statut=True).count()
            pending = count - confirmed
            
            response = f"""
📋 VOS RÉSERVATIONS PERSONNELLES - {periode}
{'='*50}

👨‍🏫 Enseignant : {user.get_full_name()}
📧 Email : {user.email}

📊 STATISTIQUES :
├─ Total : {count} réservation(s)
├─ ✅ Confirmées : {confirmed} ({confirmed/count*100:.1f}%)
└─ ⏳ En attente : {pending} ({pending/count*100:.1f}%)
"""
            
            # Grouper par date
            resas_par_date = defaultdict(list)
            for resa in reservations.order_by('date_reservation', 'heure_debut'):
                resas_par_date[resa.date_reservation].append(resa)
            
            for date_resa in sorted(resas_par_date.keys()):
                jour_nom = JOURS_SEMAINE.get(date_resa.weekday(), date_resa.strftime('%A'))
                response += f"\n📅 {jour_nom.upper()} {date_resa.strftime('%d/%m/%Y')}\n"
                
                for resa in sorted(resas_par_date[date_resa], key=lambda x: x.heure_debut):
                    heure_debut = resa.heure_debut.strftime('%H:%M') if resa.heure_debut else "??:??"
                    heure_fin = resa.heure_fin.strftime('%H:%M') if resa.heure_fin else "??:??"
                    salle_nom = resa.salle.nom if resa.salle else "Salle non précisée"
                    salle_capacite = resa.salle.capacite if resa.salle else "?"
                    campus_nom = resa.salle.campus.nom if resa.salle and resa.salle.campus else "Campus non précisé"
                    cours_code = resa.cours.code if resa.cours else "???"
                    cours_nom = resa.cours.denomination if resa.cours else "Cours"
                    
                    # Type de réservation
                    type_resa = resa.get_type_reservation_display()
                    
                    # Statut détaillé
                    if resa.statut:
                        validateur = resa.confirmed_by.get_full_name() if resa.confirmed_by else "Administration"
                        date_valid = resa.confirmation_date.strftime('%d/%m à %H:%M') if resa.confirmation_date else "date inconnue"
                        statut_str = f"✅ CONFIRMÉE par {validateur} le {date_valid}"
                    else:
                        statut_str = "⏳ EN ATTENTE DE VALIDATION"
                    
                    # Matériels détaillés
                    materiels = resa.materiels_reserves.all()
                    if materiels.exists():
                        materiels_list = []
                        for m in materiels:
                            etat = m.get_etat_display()
                            materiels_list.append(f"├─ {m.nom} ({m.reference}) - État: {etat}")
                        materiels_str = "\n".join(materiels_list)
                        type_detail = "RÉSERVATION CONJOINTE (salle + matériel)"
                    else:
                        materiels_str = "├─ Aucun matériel réservé"
                        type_detail = "RÉSERVATION DE SALLE"
                    
                    response += f"""
📖 {cours_code} - {cours_nom}
├─ 🏫 Salle : {salle_nom} (Capacité: {salle_capacite} places)
├─ 🏛️ Campus : {campus_nom}
├─ 🕒 Horaires : {heure_debut} - {heure_fin}
├─ 📝 Type : {type_resa} - {type_detail}
├─ 🛠️ Matériel réservé :
{materiels_str}
├─ 💬 Motif : {resa.motif if resa.motif else 'Non spécifié'}
└─ {statut_str}
"""
                response += "─" * 50 + "\n"
            
            return response
        
        return f"❌ Aucune réservation personnelle trouvée {f'pour {periode.lower()}' if periode != 'TOUTES VOS RÉSERVATIONS' else ''}"
    
    # ========== ADMINISTRATEUR ========== 
    elif user_role == "administrateur":
        reservations = Reservation.objects.all().select_related(
            'cours', 'salle__campus', 'enseignant', 'confirmed_by'
        ).prefetch_related('materiels_reserves')
        
        # Déterminer la période demandée
        periode = "TOUTES LES RÉSERVATIONS"
        semaine_trouvee = False
        jour_specifique = None
        date_specifique = None
        
        if message_lower:
            if "aujourd'hui" in message_lower:
                date_specifique = today
                reservations = reservations.filter(date_reservation=today)
                periode = "AUJOURD'HUI"
            elif "demain" in message_lower:
                date_specifique = today + timedelta(days=1)
                reservations = reservations.filter(date_reservation=date_specifique)
                periode = "DEMAIN"
            elif "semaine" in message_lower:
                if "semaine prochaine" in message_lower:
                    week_start = today + timedelta(days=(7 - today.weekday()))
                else:
                    week_start = today - timedelta(days=today.weekday())
                week_end = week_start + timedelta(days=6)
                reservations = reservations.filter(date_reservation__range=[week_start, week_end])
                periode = f"SEMAINE DU {week_start.strftime('%d/%m/%Y')} AU {week_end.strftime('%d/%m/%Y')}"
                semaine_trouvee = True
            else:
                # Recherche par jour spécifique
                for day_name, day_num in JOURS_SEMAINE_MAP.items():
                    if day_name in message_lower:
                        today_weekday = today.weekday()
                        days_ahead = day_num - today_weekday
                        
                        if "semaine prochaine" in message_lower or "prochaine" in message_lower:
                            days_ahead += 7
                        
                        if days_ahead < 0:
                            days_ahead += 7
                        
                        jour_specifique = day_num
                        target_date = today + timedelta(days=days_ahead)
                        reservations = reservations.filter(date_reservation=target_date)
                        periode = f"POUR {day_name.upper()} {target_date.strftime('%d/%m/%Y')}"
                        break
                
                # Recherche par date spécifique
                if not jour_specifique:
                    import re
                    date_pattern = re.search(r'(\d{1,2}[/-]\d{1,2}[/-]\d{4})', message_lower)
                    if date_pattern:
                        date_str = date_pattern.group(1)
                        try:
                            if '/' in date_str:
                                date_specifique = datetime.strptime(date_str, '%d/%m/%Y').date()
                            else:
                                date_specifique = datetime.strptime(date_str, '%d-%m-%Y').date()
                            reservations = reservations.filter(date_reservation=date_specifique)
                            jour_nom = JOURS_SEMAINE.get(date_specifique.weekday(), date_specifique.strftime('%A'))
                            periode = f"POUR {jour_nom.upper()} {date_specifique.strftime('%d/%m/%Y')}"
                        except ValueError:
                            pass
        
        total = reservations.count()
        confirmed = reservations.filter(statut=True).count()
        pending = total - confirmed
        
        response = f"""
📊 TABLEAU DE BORD DES RÉSERVATIONS - {periode}
{'='*50}

📅 Date du rapport : {today.strftime('%d/%m/%Y')}
🕒 Heure : {current_time}

📈 STATISTIQUES GLOBALES :
├─ Volume total : {total} réservations
├─ ✅ Confirmées : {confirmed} ({confirmed/total*100 if total > 0 else 0:.1f}%)
└─ ⏳ En attente : {pending} ({pending/total*100 if total > 0 else 0:.1f}%)
"""
        
        # Grouper par date
        resas_par_date = defaultdict(list)
        for resa in reservations.order_by('date_reservation', 'heure_debut')[:20]:
            resas_par_date[resa.date_reservation].append(resa)
        
        for date_resa in sorted(resas_par_date.keys()):
            jour_nom = JOURS_SEMAINE.get(date_resa.weekday(), date_resa.strftime('%A'))
            response += f"\n📅 {jour_nom.upper()} {date_resa.strftime('%d/%m/%Y')}\n"
            
            for resa in sorted(resas_par_date[date_resa], key=lambda x: x.heure_debut):
                heure_debut = resa.heure_debut.strftime('%H:%M') if resa.heure_debut else "??:??"
                heure_fin = resa.heure_fin.strftime('%H:%M') if resa.heure_fin else "??:??"
                salle_nom = resa.salle.nom if resa.salle else "Salle ???"
                campus_nom = resa.salle.campus.nom if resa.salle and resa.salle.campus else "Campus ???"
                cours_code = resa.cours.code if resa.cours else "???"
                cours_nom = resa.cours.denomination if resa.cours else "Cours"
                enseignant = resa.enseignant.get_full_name() if resa.enseignant else "Enseignant ???"
                
                # Type de réservation
                type_resa = resa.get_type_reservation_display()
                
                # Statut
                if resa.statut:
                    validateur = resa.confirmed_by.get_full_name() if resa.confirmed_by else "Système"
                    statut_str = f"✅ CONFIRMÉE par {validateur}"
                else:
                    statut_str = "⏳ EN ATTENTE DE VALIDATION"
                
                # Matériels
                materiels = resa.materiels_reserves.all()
                if materiels.exists():
                    materiels_list = [f"{m.nom} ({m.reference})" for m in materiels]
                    materiels_str = ", ".join(materiels_list)
                    type_detail = "Réservation conjointe (salle + matériel)"
                else:
                    materiels_str = "Aucun matériel"
                    type_detail = "Réservation de salle"
                
                response += f"""
📖 {cours_code} - {cours_nom}
├─ 👨‍🏫 Enseignant : {enseignant}
├─ 🏫 Salle : {salle_nom} - {campus_nom}
├─ 🛠️ Matériel : {materiels_str}
├─ 📝 Type : {type_resa} - {type_detail}
└─ {statut_str}
"""
            response += "─" * 50 + "\n"
        
        if total > 20:
            response += f"\n📋 {total - 20} autres réservations non affichées..."
        
        return response
    
    else:
        return "🔒 Veuillez vous connecter pour accéder aux réservations"

def get_ues_response(user_role, user):
    """Réponse détaillée pour les unités d'enseignement"""
    from emploi_du_temps.models import Enseignement
    
    if user_role == "enseignant":
        enseignements = Enseignement.objects.filter(
            enseignant_responsable=user
        ).select_related('ue__filiere').prefetch_related('emplois_set')
        
        count = enseignements.count()
        
        if count > 0:
            volume_total = sum([e.volume_horaire for e in enseignements])
            volume_planifie = sum([e.volume_horaire_planifie for e in enseignements])
            pourcentage_global = (volume_planifie / volume_total * 100) if volume_total > 0 else 0
            
            response = f"""
📚 VOS UNITÉS D'ENSEIGNEMENT
{'='*50}

👨‍🏫 Enseignant : {user.get_full_name()}
📧 Email : {user.email}

📊 VUE D'ENSEMBLE :
├─ Nombre d'UE : {count}
├─ Volume horaire total : {volume_total}h
├─ Volume planifié : {volume_planifie}h
└─ Taux de planification : {pourcentage_global:.1f}%
"""
            
            for idx, enseignement in enumerate(enseignements, 1):
                ue = enseignement.ue
                ue_code = ue.code if ue else "???"
                ue_nom = ue.denomination if ue else "UE non spécifiée"
                credits = ue.nombre_credit if ue else 0
                
                filiere_nom = ue.filiere.nom if ue and ue.filiere else "Filière non spécifiée"
                filiere_niveau = ue.filiere.niveau if ue and ue.filiere else "?"
                
                vol_total = enseignement.volume_horaire
                vol_planifie = enseignement.volume_horaire_planifie
                pourcentage = (vol_planifie / vol_total * 100) if vol_total > 0 else 0
                
                nb_seances = enseignement.emplois_set.count()
                
                response += f"""
📖 UE #{idx} : {ue_code} - {ue_nom}
├─ 🎓 Filière : {filiere_nom} ({filiere_niveau})
├─ ⭐ Crédits : {credits} ECTS
├─ 🕒 Volume : {vol_planifie}h/{vol_total}h planifié ({pourcentage:.1f}%)
├─ 👥 Étudiants : {enseignement.nombre_etudiants}
├─ 📅 Séances : {nb_seances} cours planifiés
└─ 📖 Semestre : {enseignement.semestre}
"""
            
            return response
        
        return "❌ Aucune unité d'enseignement sous votre responsabilité"
    
    elif user_role == "administrateur":
        total_ues = UniteEnseignement.objects.count()
        total_enseignements = Enseignement.objects.count()
        filieres = Filiere.objects.all()
        
        response = f"""
📊 TABLEAU DE BORD DES UNITÉS D'ENSEIGNEMENT
{'='*50}

📅 Date : {timezone.now().strftime('%d/%m/%Y')}

📈 STATISTIQUES GLOBALES :
├─ Total UE : {total_ues}
├─ Total enseignements : {total_enseignements}
└─ Filières actives : {filieres.count()}

📋 RÉPARTITION PAR FILIÈRE :
"""
        
        for filiere in filieres[:10]:
            ues_filiere = UniteEnseignement.objects.filter(filiere=filiere)
            nb_ues = ues_filiere.count()
            credits_total = sum([ue.nombre_credit for ue in ues_filiere])
            
            response += f"""
🎓 {filiere.nom} ({filiere.niveau}) :
├─ {nb_ues} UE(s)
├─ {credits_total} crédits ECTS
└─ {filiere.nombre_etudiants} étudiants
"""
        
        return response
    
    else:
        return "🔒 Information réservée aux enseignants et administrateurs"

def get_indisponibilites_response(user_role, user):
    """Réponse détaillée pour les indisponibilités"""
    from accounts.models import Indisponibilite
    from emploi_du_temps.models import Enseignement
    
    today = timezone.now().date()
    
    # ========== ÉTUDIANT ========== 
    if user_role == "étudiant" and hasattr(user, 'filiere'):
        enseignements_filiere = Enseignement.objects.filter(
            ue__filiere=user.filiere
        )
        
        indispos = Indisponibilite.objects.filter(
            enseignant__enseignement__in=enseignements_filiere
        ).select_related(
            'enseignant', 'enseignement__ue'
        ).distinct().order_by('-date_debut')
        
        count = indispos.count()
        
        if count > 0:
            current = indispos.filter(date_fin__gte=today).count()
            past = count - current
            
            response = f"""
🚫 INDISPONIBILITÉS DE VOTRE FILIÈRE
{'='*50}

🎓 Filière : {user.filiere.nom} ({user.filiere.niveau})
📚 Cycle : {user.filiere.cycle}
👥 Effectif : {user.filiere.nombre_etudiants} étudiants

📊 STATISTIQUES :
├─ Total des indisponibilités : {count}
├─ 🔴 En cours / À venir : {current}
└─ ✅ Passées : {past}
"""
            
            for idx, indispo in enumerate(indispos[:10], 1):
                date_debut = indispo.date_debut.strftime('%d/%m/%Y')
                date_fin = indispo.date_fin.strftime('%d/%m/%Y')
                motif = indispo.motif if indispo.motif else "Non spécifié"
                detail = indispo.detail if indispo.detail else "Aucun détail"
                horaire = indispo.horaire if indispo.horaire else "Toute la journée"
                jour = indispo.jour_semaine if indispo.jour_semaine else "Tous les jours"
                
                enseignant_nom = indispo.enseignant.get_full_name() if indispo.enseignant else "Enseignant non spécifié"
                ue_info = f"{indispo.enseignement.ue.code} - {indispo.enseignement.ue.denomination}" if indispo.enseignement and indispo.enseignement.ue else "Cours non spécifié"
                
                if indispo.date_debut <= today <= indispo.date_fin:
                    statut = "🔴 EN COURS"
                    impact = "Impact actuel sur vos cours"
                elif indispo.date_debut > today:
                    statut = "🟡 À VENIR"
                    impact = "Impact futur sur vos cours"
                else:
                    statut = "✅ PASSÉE"
                    impact = "Période terminée"
                
                duree_jours = (indispo.date_fin - indispo.date_debut).days + 1
                
                response += f"""
🚫 INDISPONIBILITÉ #{idx} - {statut}
├─ 👨‍🏫 Enseignant : {enseignant_nom}
├─ 📚 Cours concerné : {ue_info}
├─ 📅 Période : Du {date_debut} au {date_fin} ({duree_jours} jours)
├─ 🕒 Horaire : {horaire}
├─ 📆 Jour(s) : {jour}
├─ 💬 Motif : {motif}
├─ 📝 Détail : {detail}
└─ ⚠️ {impact}
"""
            
            return response
        
        return "✅ Aucune indisponibilité déclarée pour les enseignants de votre filière"
    
    # ========== ENSEIGNANT ========== 
    elif user_role == "enseignant":
        indispos = Indisponibilite.objects.filter(
            enseignant=user
        ).select_related('enseignement__ue').order_by('-date_debut')
        
        count = indispos.count()
        
        if count > 0:
            current = indispos.filter(date_fin__gte=today).count()
            past = count - current
            
            response = f"""
🚫 VOS INDISPONIBILITÉS
{'='*50}

👨‍🏫 Enseignant : {user.get_full_name()}
📧 Email : {user.email}

📊 STATISTIQUES :
├─ Total historique : {count} période(s)
├─ 🔴 En cours / À venir : {current}
└─ ✅ Passées : {past}
"""
            
            for idx, indispo in enumerate(indispos[:10], 1):
                date_debut = indispo.date_debut.strftime('%d/%m/%Y')
                date_fin = indispo.date_fin.strftime('%d/%m/%Y')
                motif = indispo.motif if indispo.motif else "Non spécifié"
                detail = indispo.detail if indispo.detail else "Aucun détail"
                horaire = indispo.horaire if indispo.horaire else "Toute la journée"
                jour = indispo.jour_semaine if indispo.jour_semaine else "Tous les jours"
                
                ue_info = f"{indispo.enseignement.ue.code} - {indispo.enseignement.ue.denomination}" if indispo.enseignement and indispo.enseignement.ue else "Enseignement non spécifié"
                
                if indispo.date_debut <= today <= indispo.date_fin:
                    statut = "🔴 EN COURS"
                elif indispo.date_debut > today:
                    statut = "🟡 À VENIR"
                else:
                    statut = "✅ PASSÉE"
                
                duree_jours = (indispo.date_fin - indispo.date_debut).days + 1
                
                response += f"""
🚫 INDISPONIBILITÉ #{idx} - {statut}
├─ 📅 Période : Du {date_debut} au {date_fin} ({duree_jours} jours)
├─ 🕒 Horaire : {horaire}
├─ 📆 Jour(s) : {jour}
├─ 📚 Enseignement : {ue_info}
├─ 💬 Motif : {motif}
└─ 📝 Détail : {detail}
"""
            
            return response
        
        return "✅ Aucune indisponibilité déclarée"
    
    # ========== ADMINISTRATEUR ========== 
    elif user_role == "administrateur":
        total_indispos = Indisponibilite.objects.count()
        current_indispos = Indisponibilite.objects.filter(
            date_debut__lte=today, date_fin__gte=today
        ).count()
        
        enseignants_indispo = Indisponibilite.objects.filter(
            date_debut__lte=today, date_fin__gte=today
        ).values('enseignant').distinct().count()
        
        filieres_concernees = Indisponibilite.objects.filter(
            date_debut__lte=today, date_fin__gte=today
        ).values('enseignement__ue__filiere__nom').distinct().count()
        
        response = f"""
📊 TABLEAU DE BORD DES INDISPONIBILITÉS
{'='*50}

📅 Date : {today.strftime('%d/%m/%Y')}

📈 STATISTIQUES GLOBALES :
├─ Total des indisponibilités : {total_indispos}
├─ 🔴 Indisponibilités en cours : {current_indispos}
├─ 👨‍🏫 Enseignants indisponibles : {enseignants_indispo}
└─ 🎓 Filières concernées : {filieres_concernees}

🚫 INDISPONIBILITÉS ACTUELLES :
"""
        
        indispos_actuelles = Indisponibilite.objects.filter(
            date_debut__lte=today, date_fin__gte=today
        ).select_related('enseignant', 'enseignement__ue', 'enseignement__ue__filiere')[:5]
        
        for indispo in indispos_actuelles:
            ens = indispo.enseignant.get_full_name()
            ue = indispo.enseignement.ue.code if indispo.enseignement and indispo.enseignement.ue else "???"
            ue_nom = indispo.enseignement.ue.denomination if indispo.enseignement and indispo.enseignement.ue else "Cours non spécifié"
            filiere = indispo.enseignement.ue.filiere.nom if indispo.enseignement and indispo.enseignement.ue and indispo.enseignement.ue.filiere else "Filière non spécifiée"
            motif = indispo.motif[:50] + "..." if indispo.motif and len(indispo.motif) > 50 else (indispo.motif if indispo.motif else "Non spécifié")
            
            response += f"""
👨‍🏫 {ens} - {ue} ({ue_nom})
├─ 🎓 Filière : {filiere}
├─ 📅 Jusqu'au : {indispo.date_fin.strftime('%d/%m/%Y')}
├─ 🕒 Horaire : {indispo.horaire if indispo.horaire else 'Toute la journée'}
└─ 💬 Motif : {motif}
"""
        
        return response
    
    else:
        return "🔒 Information réservée aux enseignants et administrateurs"

def get_salles_response(user_role, message_lower=None):
    """Réponse détaillée pour les salles, avec recherche de disponibilité pour les enseignants."""
    from reservation.models import Salle, Reservation
    from emploi_du_temps.models import Emplois, Campus
    from django.utils import timezone
    from datetime import datetime, time, timedelta, date
    import re

    # Début de la logique de parsing pour la recherche par date/heure
    target_date = None
    target_time = None
    is_filtered_by_time = False

    if message_lower and user_role == "enseignant":
        time_pattern = re.search(r'(\d{1,2})h(\d{2})?', message_lower)
        if not time_pattern:
            time_pattern = re.search(r'(\d{1,2}):(\d{2})', message_lower)
        
        if time_pattern:
            hour = int(time_pattern.group(1))
            minute = int(time_pattern.group(2)) if time_pattern.group(2) else 0
            if 0 <= hour < 24 and 0 <= minute < 60:
                target_time = time(hour, minute)

        today = timezone.now().date()
        if "demain" in message_lower:
            target_date = today + timedelta(days=1)
        elif "aujourd'hui" in message_lower:
            target_date = today
        else:
            JOURS_SEMAINE_MAP = {
                'lundi': 0, 'mardi': 1, 'mercredi': 2, 'jeudi': 3,
                'vendredi': 4, 'samedi': 5, 'dimanche': 6
            }
            for day_name, day_num in JOURS_SEMAINE_MAP.items():
                if day_name in message_lower:
                    days_ahead = day_num - today.weekday()
                    if "semaine prochaine" in message_lower or "prochaine" in message_lower:
                        days_ahead += 7
                    if days_ahead < 0:
                        days_ahead += 7
                    target_date = today + timedelta(days=days_ahead)
                    break
            
            if not target_date:
                date_pattern = re.search(r'(\d{1,2}[/-]\d{1,2}[/-]\d{4})', message_lower)
                if date_pattern:
                    date_str = date_pattern.group(1)
                    try:
                        target_date = datetime.strptime(date_str, '%d/%m/%Y').date() if '/' in date_str else datetime.strptime(date_str, '%d-%m-%Y').date()
                    except ValueError:
                        pass
        
        if target_date and target_time:
            is_filtered_by_time = True

    if is_filtered_by_time:
        # Logique pour trouver les salles libres à un moment précis
        salles = Salle.objects.filter(statut='DISPONIBLE')
        jour_index = target_date.weekday()

        emplois_occupants = Emplois.objects.filter(
            jour_index=jour_index,
            date_debut__lte=target_date,
            date_fin__gte=target_date,
            salle__isnull=False,
            horaire__isnull=False
        )
        occupied_salle_ids_emploi = set()
        for e in emplois_occupants:
            start_time = e.horaire
            duration = e.duree_creneau if e.duree_creneau else 2.0
            end_time = (datetime.combine(date.today(), start_time) + timedelta(hours=duration)).time()
            if start_time <= target_time < end_time:
                occupied_salle_ids_emploi.add(e.salle.id)

        reservations_occupantes = Reservation.objects.filter(
            date_reservation=target_date,
            statut=True,
            salle__isnull=False,
            heure_debut__lte=target_time,
            heure_fin__gt=target_time
        )
        occupied_salle_ids_reservation = set(reservations_occupantes.values_list('salle_id', flat=True))

        occupied_salle_ids = occupied_salle_ids_emploi.union(occupied_salle_ids_reservation)
        salles_libres = salles.exclude(id__in=occupied_salle_ids)
        count_libres = salles_libres.count()

        jours = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"]
        jour_nom = jours[target_date.weekday()]

        response = f"""
🏫 SALLES LIBRES POUR LE {jour_nom.upper()} {target_date.strftime('%d/%m/%Y')} À {target_time.strftime('%Hh%M')}
{'='*50}

📊 Nombre de salles libres : {count_libres}
"""

        if count_libres == 0:
            response += "\n❌ Aucune salle n'est disponible pour ce créneau."
            return response

        response += "\n📋 LISTE DES SALLES DISPONIBLES :"
        campus_list = Campus.objects.all()
        salles_found_on_campus = False
        for campus in campus_list:
            salles_campus_dispo = salles_libres.filter(campus=campus).order_by('nom')
            if salles_campus_dispo.exists():
                salles_found_on_campus = True
                response += f"\n\n🏛️ {campus.nom.upper()} - {campus.localisation}\n"
                for salle in salles_campus_dispo:
                    horaires = f"{salle.horaire_ouverture.strftime('%H:%M')} - {salle.horaire_fermeture.strftime('%H:%M')}"
                    materiels = salle.materiels.filter(statut='DISPONIBLE')
                    mat_str = "Aucun équipement spécifique"
                    if materiels.exists():
                        mat_list = [m.nom for m in materiels[:3]]
                        mat_str = ", ".join(mat_list)
                        if materiels.count() > 3:
                            mat_str += f" et {materiels.count()-3} autres"
                    response += f"""
📌 {salle.nom}
├─ 🪑 Capacité: {salle.capacite} places
├─ 🕒 Horaires d'ouverture: {horaires}
└─ 🛠️ Équipements: {mat_str}
"""

        if not salles_found_on_campus:
            response += "\n❌ Aucune salle n'est disponible pour ce créneau."
        return response
    # Fin de la nouvelle logique

    # Logique existante si pas de filtre de temps
    salles_dispo = Salle.objects.filter(statut='DISPONIBLE').select_related('campus')
    count_dispo = salles_dispo.count()
    
    if user_role == "administrateur":
        total_salles = Salle.objects.count()
        salles_occupees = Salle.objects.filter(statut='RESERVEE').count()
        salles_maintenance = Salle.objects.filter(statut='MAINTENANCE').count()
        
        capacite_totale = sum([s.capacite for s in Salle.objects.all()])
        capacite_dispo = sum([s.capacite for s in salles_dispo])
        
        response = f"""
🏫 PARC IMMOBILIER ACADÉMIQUE
{'='*50}

📅 Date : {timezone.now().strftime('%d/%m/%Y %H:%M')}

📊 STATISTIQUES GÉNÉRALES :
├─ Total des salles : {total_salles}
├─ ✅ Disponibles : {count_dispo} ({count_dispo/total_salles*100:.1f}%)
├─ 🔴 Occupées : {salles_occupees} ({salles_occupees/total_salles*100:.1f}%)
├─ 🛠️ Maintenance : {salles_maintenance}
├─ 🪑 Capacité totale : {capacite_totale} places
└─ 🪑 Capacité disponible : {capacite_dispo} places

📋 INVENTAIRE DÉTAILLÉ :
"""
        
        campus_list = Campus.objects.all()
        
        for campus in campus_list:
            salles_campus = Salle.objects.filter(campus=campus).order_by('nom')
            if salles_campus.exists():
                response += f"\n🏛️ {campus.nom.upper()} - {campus.localisation}\n"
                
                for salle in salles_campus:
                    if salle.statut == 'DISPONIBLE':
                        statut_text = "✅ DISPONIBLE"
                    elif salle.statut == 'RESERVEE':
                        statut_text = "🔴 RÉSERVÉE"
                    elif salle.statut == 'MAINTENANCE':
                        statut_text = "🛠️ EN MAINTENANCE"
                    else:
                        statut_text = "❌ INDISPONIBLE"
                    
                    horaires = f"{salle.horaire_ouverture.strftime('%H:%M')} - {salle.horaire_fermeture.strftime('%H:%M')}"
                    materiels_count = salle.materiels.count()
                    
                    response += f"""
📌 {salle.nom}
├─ {statut_text}
├─ 🪑 Capacité: {salle.capacite} places
├─ 🕒 Horaires: {horaires}
└─ 🛠️ Équipements: {materiels_count}
"""
        
        return response
    
    elif user_role in ["enseignant", "étudiant"]:
        response = f"""
🏫 SALLES DISPONIBLES ACTUELLEMENT
{'='*50}

🕒 Mis à jour : {timezone.now().strftime('%H:%M')}
📊 Nombre de salles libres : {count_dispo}

📋 LISTE DES SALLES DISPONIBLES :
"""
        
        campus_list = Campus.objects.all()
        
        for campus in campus_list:
            salles_campus_dispo = salles_dispo.filter(campus=campus).order_by('nom')
            
            if salles_campus_dispo.exists():
                response += f"\n🏛️ {campus.nom} - {campus.localisation}\n"
                
                for salle in salles_campus_dispo[:5]:
                    horaires = f"{salle.horaire_ouverture.strftime('%H:%M')} - {salle.horaire_fermeture.strftime('%H:%M')}"
                    
                    materiels = salle.materiels.filter(statut='DISPONIBLE')
                    if materiels.exists():
                        mat_list = [m.nom for m in materiels[:3]]
                        mat_str = ", ".join(mat_list)
                        if materiels.count() > 3:
                            mat_str += f" +{materiels.count()-3}"
                    else:
                        mat_str = "Aucun équipement spécifique"
                    
                    response += f"""
📌 {salle.nom}
├─ 🪑 Capacité: {salle.capacite} places
├─ 🕒 Horaires: {horaires}
└─ 🛠️ Équipements: {mat_str}
"""
        
        return response
    
    else:
        return f"🏫 {count_dispo} salle(s) disponible(s) - 🔒 Connectez-vous pour plus de détails"

def get_materiels_response(user_role):
    """Réponse détaillée pour les matériels"""
    from reservation.models import Materiel
    
    materiels_dispo = Materiel.objects.filter(
        statut='DISPONIBLE', quantite_disponible__gt=0
    ).select_related('salle_affectee__campus')
    
    count_dispo = materiels_dispo.count()
    
    if user_role == "administrateur":
        total_materiels = Materiel.objects.count()
        materiels_reserves = Materiel.objects.filter(statut='RESERVE').count()
        materiels_indispo = Materiel.objects.filter(statut='INDISPONIBLE').count()
        
        quantite_totale = sum([m.quantite for m in Materiel.objects.all()])
        quantite_dispo = sum([m.quantite_disponible for m in materiels_dispo])
        
        response = f"""
🛠️ PARC MATÉRIEL ACADÉMIQUE
{'='*50}

📅 Date : {timezone.now().strftime('%d/%m/%Y %H:%M')}

📊 STATISTIQUES GÉNÉRALES :
├─ Total types d'équipements : {total_materiels}
├─ ✅ Disponibles : {count_dispo} ({count_dispo/total_materiels*100 if total_materiels > 0 else 0:.1f}%)
├─ 🔴 Réservés : {materiels_reserves}
├─ ❌ Indisponibles : {materiels_indispo}
├─ 📦 Quantité totale : {quantite_totale} unités
└─ 📦 Quantité disponible : {quantite_dispo} unités

📋 INVENTAIRE DÉTAILLÉ :
"""
        
        types_materiel = Materiel.TypeMateriel.choices
        
        for type_code, type_label in types_materiel:
            materiels_type = Materiel.objects.filter(type_materiel=type_code).order_by('nom')
            
            if materiels_type.exists():
                response += f"\n{type_label.upper()}\n"
                
                for mat in materiels_type:
                    if mat.statut == 'DISPONIBLE':
                        statut_text = "✅ DISPONIBLE"
                    elif mat.statut == 'RESERVE':
                        statut_text = "🔴 RÉSERVÉ"
                    else:
                        statut_text = "❌ INDISPONIBLE"
                    
                    etat_text = mat.get_etat_display()
                    
                    if mat.salle_affectee:
                        localisation = f"{mat.salle_affectee.nom}"
                        if mat.salle_affectee.campus:
                            localisation += f" - {mat.salle_affectee.campus.nom}"
                    else:
                        localisation = "Stock central"
                    
                    dispo_pct = (mat.quantite_disponible / mat.quantite * 100) if mat.quantite > 0 else 0
                    
                    response += f"""
📦 {mat.nom} ({mat.reference})
├─ {statut_text}
├─ 📊 Quantité: {mat.quantite_disponible}/{mat.quantite} ({dispo_pct:.0f}%)
├─ 🏷️ État: {etat_text}
└─ 📍 Localisation: {localisation}
"""
        
        return response
    
    elif user_role in ["enseignant", "étudiant"]:
        response = f"""
🛠️ MATÉRIELS PÉDAGOGIQUES DISPONIBLES
{'='*50}

🕒 Mis à jour : {timezone.now().strftime('%H:%M')}
📊 Types disponibles : {count_dispo}

📋 LISTE DU MATÉRIEL :
"""
        
        types_materiel = Materiel.TypeMateriel.choices
        
        for type_code, type_label in types_materiel:
            materiels_type_dispo = materiels_dispo.filter(type_materiel=type_code).order_by('nom')
            
            if materiels_type_dispo.exists():
                response += f"\n{type_label}\n"
                
                for mat in materiels_type_dispo[:5]:
                    localisation = mat.salle_affectee.nom if mat.salle_affectee else "Stock central"
                    campus = mat.salle_affectee.campus.nom if mat.salle_affectee and mat.salle_affectee.campus else ""
                    
                    response += f"""
📦 {mat.nom}
├─ ✅ Disponible: {mat.quantite_disponible} unité(s)
├─ 🏷️ État: {mat.get_etat_display()}
├─ 📍 {localisation} {campus}
└─ 🔢 Référence: {mat.reference}
"""
        
        return response
    
    else:
        return f"🛠️ {count_dispo} type(s) de matériel disponible(s) - 🔒 Connectez-vous pour plus de détails"

def get_statistiques_response(user_role):
    """Réponse détaillée pour les statistiques"""
    if user_role == "administrateur":
        from django.db.models import Count
        from accounts.models import User
        
        today = timezone.now().date()
        
        # Utilisateurs
        total_users = User.objects.count()
        enseignants = User.objects.filter(role='enseignant').count()
        etudiants = User.objects.filter(role='etudiant').count()
        administrateurs = User.objects.filter(role='administrateur').count()
        
        # Réservations
        total_resas = Reservation.objects.count()
        resas_confirmees = Reservation.objects.filter(statut=True).count()
        resas_attente = total_resas - resas_confirmees
        resas_aujourdhui = Reservation.objects.filter(date_reservation=today).count()
        
        # Salles
        salles_total = Salle.objects.count()
        salles_dispo = Salle.objects.filter(statut='DISPONIBLE').count()
        salles_occupees = Salle.objects.filter(statut='RESERVEE').count()
        
        # Emplois du temps
        emplois_total = Emplois.objects.count()
        today_weekday = today.weekday()
        week_start = today - timedelta(days=today.weekday())
        week_end = week_start + timedelta(days=6)
        emplois_aujourdhui = Emplois.objects.filter(
            date_debut__lte=today,
            date_fin__gte=today,
            jour_index=today_weekday
        ).count()
        emplois_semaine = Emplois.objects.filter(
            date_fin__gte=week_start,
            date_debut__lte=week_end
        ).count()
        
        # Enseignements
        enseignements_total = Enseignement.objects.count()
        enseignements_actifs = Enseignement.objects.filter(emplois__isnull=False).distinct().count()
        
        return f"""
📊 TABLEAU DE BORD GÉNÉRAL - SMARTPLANU
{'='*50}

📅 Date : {today.strftime('%d/%m/%Y')}
🕒 Heure : {timezone.now().strftime('%H:%M')}

👥 POPULATION UTILISATEURS :
├─ Total utilisateurs : {total_users}
├─ 👨‍🏫 Enseignants : {enseignants} ({enseignants/total_users*100:.1f}%)
├─ 🎓 Étudiants : {etudiants} ({etudiants/total_users*100:.1f}%)
└─ 👨‍💼 Administrateurs : {administrateurs}

📋 ACTIVITÉ DE RÉSERVATION :
├─ Total réservations : {total_resas}
├─ ✅ Confirmées : {resas_confirmees} ({resas_confirmees/total_resas*100 if total_resas > 0 else 0:.1f}%)
├─ ⏳ En attente : {resas_attente}
└─ 📅 Aujourd'hui : {resas_aujourdhui}

🏫 GESTION DU PATRIMOINE :
├─ Total salles : {salles_total}
├─ ✅ Disponibles : {salles_dispo} ({salles_dispo/salles_total*100:.1f}%)
└─ 🔴 Occupées : {salles_occupees}

📚 VIE ACADÉMIQUE :
├─ Cours planifiés : {emplois_total}
├─ 📅 Aujourd'hui : {emplois_aujourdhui}
├─ 📅 Cette semaine : {emplois_semaine}
├─ Enseignements : {enseignements_total}
└─ Enseignements actifs : {enseignements_actifs}

✅ ÉTAT DU SYSTÈME : OPTIMAL
"""
    
    else:
        return "🔒 Les statistiques sont réservées aux administrateurs"

def get_notifications_response(user_role, user):
    """Réponse détaillée pour les notifications"""
    from accounts.models import Notification
    
    if user_role == "enseignant":
        notifications = Notification.objects.filter(
            recipient=user, read=False
        ).order_by('-timestamp')
        
        count_unread = notifications.count()
        
        if count_unread > 0:
            response = f"""
🔔 VOS NOTIFICATIONS NON LUES
{'='*50}

👨‍🏫 Enseignant : {user.get_full_name()}
📊 Nombre : {count_unread} notification(s)

📋 DÉTAIL DES ALERTES :
"""
            
            for idx, notif in enumerate(notifications[:10], 1):
                time_diff = timezone.now() - notif.timestamp
                
                if time_diff.days > 0:
                    time_str = f"Il y a {time_diff.days} jour(s)"
                elif time_diff.seconds // 3600 > 0:
                    time_str = f"Il y a {time_diff.seconds // 3600} heure(s)"
                elif time_diff.seconds // 60 > 0:
                    time_str = f"Il y a {time_diff.seconds // 60} minute(s)"
                else:
                    time_str = "À l'instant"
                
                message_lower = notif.message.lower()
                if any(word in message_lower for word in ['urgent', 'important', 'annulé', 'modifié']):
                    priorite = "🔴 URGENT"
                elif any(word in message_lower for word in ['nouvelle', 'rappel']):
                    priorite = "🟡 NORMAL"
                else:
                    priorite = "🔵 INFO"
                
                response += f"""
🔔 NOTIFICATION #{idx} - {priorite}
├─ 📅 {notif.timestamp.strftime('%d/%m/%Y à %H:%M')} ({time_str})
└─ 💬 {notif.message}
"""
            
            return response
        
        return "✅ Aucune notification non lue"
    
    else:
        return "🔒 Le système de notifications est réservé aux enseignants"

def get_profil_response(user_role, user):
    """Réponse détaillée pour le profil"""
    if user.is_authenticated:
        from emploi_du_temps.models import Enseignement
        from reservation.models import Reservation
        
        response = f"""
👤 VOTRE PROFIL DÉTAILLÉ
{'='*50}

📋 INFORMATIONS PERSONNELLES :
├─ 👤 Nom complet : {user.get_full_name()}
├─ 🎭 Rôle : {user.get_role_display()}
├─ 📧 Email : {user.email}
├─ 🚻 Sexe : {user.get_sexe_display() if user.sexe else 'Non spécifié'}
├─ 📅 Date d'inscription : {user.date_joined.strftime('%d/%m/%Y')}
└─ ✅ Statut du compte : {'ACTIF' if user.is_active else 'INACTIF'}
"""
        
        if user_role == "étudiant" and hasattr(user, 'filiere') and user.filiere:
            from emploi_du_temps.models import Emplois
            
            nb_cours = Emplois.objects.filter(filiere=user.filiere).count()
            nb_ues = Emplois.objects.filter(filiere=user.filiere).values('enseignement__ue').distinct().count()
            
            response += f"""
🎓 INFORMATIONS ACADÉMIQUES :
├─ Filière : {user.filiere.nom}
├─ Niveau : {user.filiere.niveau}
├─ Cycle : {user.filiere.cycle}
├─ Matricule : {getattr(user, 'matricule', 'Non spécifié')}
├─ Effectif : {user.filiere.nombre_etudiants} étudiants
├─ Cours planifiés : {nb_cours}
└─ Unités d'enseignement : {nb_ues}
"""
        
        elif user_role == "enseignant":
            enseignements = Enseignement.objects.filter(enseignant_responsable=user)
            reservations = Reservation.objects.filter(enseignant=user)
            indispos = Indisponibilite.objects.filter(enseignant=user)
            
            ues_count = enseignements.count()
            reservations_count = reservations.count()
            indispos_count = indispos.count()
            volume_horaire_total = sum([e.volume_horaire for e in enseignements])
            
            response += f"""
👨‍🏫 INFORMATIONS PROFESSIONNELLES :
├─ Spécialité : {getattr(user, 'specialite', 'Non spécifiée')}
├─ Disponibilité : {'✅ DISPONIBLE' if user.disponible else '❌ INDISPONIBLE'}
├─ Unités d'enseignement : {ues_count} UE(s)
├─ Volume horaire total : {volume_horaire_total}h
├─ Réservations effectuées : {reservations_count}
└─ Indisponibilités déclarées : {indispos_count}
"""
            
            if ues_count > 0:
                response += f"\n📚 VOS UNITÉS D'ENSEIGNEMENT :"
                for e in enseignements[:5]:
                    ue_info = f"{e.ue.code} - {e.ue.denomination}" if e.ue else "UE non spécifiée"
                    response += f"\n├─ {ue_info} ({e.volume_horaire}h)"
        
        elif user_role == "administrateur":
            total_users = User.objects.count()
            total_resas = Reservation.objects.count()
            total_salles = Salle.objects.count()
            
            response += f"""
👨‍💼 PRIVILÈGES SYSTÈME :
├─ Niveau d'accès : ADMINISTRATION COMPLÈTE
├─ Utilisateurs gérés : {total_users}
├─ Réservations totales : {total_resas}
├─ Salles disponibles : {total_salles}
└─ Dernière connexion : {user.last_login.strftime('%d/%m/%Y à %H:%M') if user.last_login else 'Première connexion'}
"""
        
        return response
    
    else:
        return "🔒 Veuillez vous connecter pour voir votre profil"

def get_greeting_response(user_role, user):
    """Réponse de salutation personnalisée"""
    from django.utils import timezone
    
    current_hour = timezone.now().hour
    current_date = timezone.now()
    
    if current_hour < 12:
        greeting = "Bonjour"
        moment = "matinée"
    elif current_hour < 18:
        greeting = "Bon après-midi"
        moment = "après-midi"
    else:
        greeting = "Bonsoir"
        moment = "soirée"
    
    if user.is_authenticated:
        greeting += f" {user.get_full_name()}"
    
    greeting_header = f"""
🎉 BIENVENUE SUR SMARTPLANU
{'='*50}

{greeting} !

🤖 Je suis SmartBot, votre assistant intelligent pour la gestion 
académique de SmartPlanU.

📅 Nous sommes le {current_date.strftime('%A %d %B %Y')}
🕒 Il est actuellement {current_date.strftime('%H:%M')}
"""
    
    if user_role == "étudiant":
        greeting_content = f"""
🎓 ESPACE ÉTUDIANT

🎯 JE PEUX VOUS AIDER AVEC :

📅 EMPLOI DU TEMPS :
├─ "Mon emploi du temps aujourd'hui"
├─ "Cours de demain"
├─ "Tout mon emploi du temps"
├─ "Mon emploi du temps lundi semaine prochaine"
└─ "Emploi du temps semaine du 12/09/2025"

📋 RÉSERVATIONS :
├─ "Réservations de ma filière"
└─ "Prochaines réservations"

🏫 INFRASTRUCTURE :
├─ "Salles disponibles"
└─ "Matériel disponible"

👤 PROFIL :
├─ "Mon profil"
└─ "Ma filière"
"""
    
    elif user_role == "enseignant":
        from emploi_du_temps.models import Enseignement
        from reservation.models import Reservation
        from accounts.models import Notification
        
        nb_ues = Enseignement.objects.filter(enseignant_responsable=user).count()
        nb_notifs = Notification.objects.filter(recipient=user, read=False).count()
        nb_resas_attente = Reservation.objects.filter(enseignant=user, statut=False).count()
        
        greeting_content = f"""
👨‍🏫 ESPACE ENSEIGNANT

📊 APERÇU RAPIDE :
├─ Unités d'enseignement : {nb_ues}
├─ Notifications non lues : {nb_notifs}
└─ Réservations en attente : {nb_resas_attente}

🎯 JE PEUX VOUS ASSISTER POUR :

📚 ENSEIGNEMENTS :
├─ "Mes UEs"
└─ "Mes unités d'enseignement"

📅 PLANNING :
├─ "Mon emploi du temps"
├─ "Mes cours aujourd'hui"
├─ "Mes cours demain"
├─ "Mon emploi du temps lundi semaine prochaine"
└─ "Emploi du temps semaine du 12/09/2025"

📋 RÉSERVATIONS :
├─ "Mes réservations"
└─ "Réservations en attente"

🚫 INDISPONIBILITÉS :
├─ "Mes indisponibilités"
└─ "Périodes d'absence"
"""
    
    elif user_role == "administrateur":
        from accounts.models import User
        from reservation.models import Reservation, Salle
        
        nb_users = User.objects.count()
        nb_resas_attente = Reservation.objects.filter(statut=False).count()
        nb_salles_dispo = Salle.objects.filter(statut='DISPONIBLE').count()
        
        greeting_content = f"""
👨‍💼 ESPACE ADMINISTRATEUR

📊 ÉTAT DU SYSTÈME :
├─ Statut : ✅ OPÉRATIONNEL
├─ Utilisateurs actifs : {nb_users}
├─ Réservations à valider : {nb_resas_attente}
└─ Salles disponibles : {nb_salles_dispo}

🎯 VOUS AVEZ ACCÈS À :

📊 STATISTIQUES :
├─ "Statistiques générales"
└─ "Tableau de bord"

👥 GESTION UTILISATEURS :
├─ "Liste des utilisateurs"
└─ "Enseignants actifs"

📋 RÉSERVATIONS :
├─ "Toutes les réservations"
└─ "Réservations en attente"

🏫 INFRASTRUCTURE :
├─ "État des salles"
└─ "Inventaire du matériel"
"""
    
    else:
        greeting_content = """
👤 ESPACE VISITEUR

ℹ️ INFORMATIONS DISPONIBLES :

📖 À PROPOS :
├─ "Qu'est-ce que SmartPlanU ?"
└─ "Fonctionnalités du système"

🔐 CONNEXION :
├─ "Comment se connecter ?"
└─ "Créer un compte"

⚠️ ACCÈS LIMITÉ

Pour accéder à toutes les fonctionnalités de SmartPlanU :
   1. 🔑 Connectez-vous avec vos identifiants
   2. 📞 Ou contactez l'administration pour créer un compte
"""
    
    footer = f"""
🤖 SMARTBOT - Assistant Intelligent SmartPlanU
💬 Posez-moi vos questions en langage naturel !

✨ Bonne {moment} !
"""
    
    return greeting_header + greeting_content + footer

def get_help_response(user_role):
    """Réponse d'aide contextuelle"""
    
    help_header = f"""
❓ GUIDE D'AIDE - SMARTBOT
{'='*50}

🤖 Assistant Intelligent pour SmartPlanU
🔄 Version 2.0 - Mise à jour {timezone.now().strftime('%d/%m/%Y')}
"""
    
    if user_role == "étudiant":
        help_content = """
📅 EMPLOI DU TEMPS :
├─ "Mon emploi du temps" - Vue générale
├─ "Cours aujourd'hui" - Planning du jour
├─ "Cours demain" - Planning du lendemain
├─ "Tout mon emploi du temps" - Planning complet
├─ "Mon emploi du temps lundi" - Pour un jour spécifique
├─ "Mon emploi du temps lundi semaine prochaine" - Jour de la semaine prochaine
└─ "Emploi du temps semaine du 12/09/2025" - Semaine spécifique

📋 RÉSERVATIONS :
├─ "Réservations de ma filière" - Toutes les réservations
└─ "Prochaines réservations" - Réservations à venir

🏫 INFRASTRUCTURE :
├─ "Salles disponibles" - Espaces libres
└─ "Matériel disponible" - Équipements accessibles

👤 PROFIL :
├─ "Mon profil" - Informations personnelles
└─ "Ma filière" - Détails académiques

💡 EXEMPLES :
├─ "Quels sont mes cours aujourd'hui ?"
├─ "Mon emploi du temps pour demain"
├─ "Réservations de ma filière cette semaine"
├─ "Quelles salles sont libres ?"
├─ "Mon emploi du temps lundi semaine prochaine"
└─ "Emploi du temps semaine du 15/09/2025"
"""
    
    elif user_role == "enseignant":
        help_content = """
📚 UNITÉS D'ENSEIGNEMENT :
├─ "Mes UEs" - Liste de vos unités
└─ "Détails de mes UEs" - Informations détaillées

📅 EMPLOI DU TEMPS :
├─ "Mon emploi du temps" - Vue générale
├─ "Mes cours aujourd'hui" - Planning du jour
├─ "Mes cours demain" - Planning du lendemain
├─ "Planning de la semaine" - Vue hebdomadaire
├─ "Mon emploi du temps lundi" - Pour un jour spécifique
├─ "Mon emploi du temps lundi semaine prochaine" - Jour de la semaine prochaine
└─ "Emploi du temps semaine du 12/09/2025" - Semaine spécifique

📋 RÉSERVATIONS :
├─ "Mes réservations" - Toutes vos réservations
├─ "Réservations en attente" - À valider
└─ "Historique des réservations" - Passées

🚫 INDISPONIBILITÉS :
├─ "Mes indisponibilités" - Liste complète
└─ "Périodes d'absence" - En cours

🔔 NOTIFICATIONS :
├─ "Mes notifications" - Toutes les notifications
└─ "Alertes non lues" - Non consultées

💡 EXEMPLES :
├─ "Quelles sont mes UEs ?"
├─ "Montrez-moi mes réservations confirmées"
├─ "Quelles sont mes indisponibilités cette semaine ?"
├─ "Y a-t-il des salles libres vendredi après-midi ?"
├─ "Mon emploi du temps lundi semaine prochaine"
└─ "Emploi du temps semaine du 15/09/2025"
"""
    
    elif user_role == "administrateur":
        help_content = """
📊 STATISTIQUES :
├─ "Statistiques générales" - Tableau de bord complet
├─ "Statistiques utilisateurs" - Démographie des utilisateurs
└─ "Statistiques réservations" - Activité de réservation

👥 GESTION UTILISATEURS :
├─ "Nombre d'utilisateurs" - Effectifs par rôle
├─ "Utilisateurs récents" - Nouvelles inscriptions
└─ "Enseignants actifs" - Corps enseignant connecté

📋 RÉSERVATIONS :
├─ "Toutes les réservations" - Vue administrative
├─ "Réservations aujourd'hui" - Activité du jour
└─ "Réservations en attente" - Demandes à valider

🏫 INFRASTRUCTURE :
├─ "État des salles" - Parc immobilier complet
└─ "Matériels disponibles" - Stock et disponibilité

🚫 INDISPONIBILITÉS :
├─ "Indisponibilités enseignants" - Vue globale
└─ "Indisponibilités actuelles" - Impact en temps réel

💡 EXEMPLES :
├─ "Donnez-moi les statistiques du mois"
├─ "Combien de réservations cette semaine ?"
├─ "Quels enseignants sont indisponibles demain ?"
└─ "État du parc matériel actuel"
"""
    
    else:
        help_content = """
ℹ️ INFORMATIONS GÉNÉRALES :
├─ "Présentation du système" - Fonctionnalités principales
├─ "Comment se connecter" - Procédure d'authentification
└─ "Contacts et support" - Assistance technique

⚠️ ACCÈS LIMITÉ :
├─ Les fonctionnalités complètes nécessitent une connexion
└─ Connectez-vous pour découvrir toutes les fonctionnalités

📞 SUPPORT :
├─ 📧 Email : support@smartplanu.com
└─ 🏢 Bureau : Administration, Campus Principal
"""
    
    return help_header + help_content

def get_default_response(user_role):
    """Réponse par défaut lorsque l'intention n'est pas reconnue"""
    if user_role == "étudiant":
        return """
❓ Je n'ai pas bien compris votre demande.

🎯 Voici ce que je peux vous aider :
├─ 📅 Votre emploi du temps (aujourd'hui, demain, semaine, jour spécifique)
├─ 📋 Les réservations de votre filière
├─ 🏫 Les salles disponibles
└─ 👤 Votre profil étudiant

💡 Essayez de formuler votre demande autrement !
"""
    elif user_role == "enseignant":
        return """
❓ Je n'ai pas bien compris votre demande.

🎯 Voici ce que je peux vous aider :
├─ 📅 Votre emploi du temps et vos UEs
├─ 📋 Vos réservations personnelles
├─ 🚫 Vos indisponibilités
└─ 🏫 Les salles et matériels disponibles

💡 Essayez de formuler votre demande autrement !
"""
    elif user_role == "administrateur":
        return """
❓ Je n'ai pas bien compris votre demande.

🎯 Voici ce que je peux vous aider :
├─ 📊 Statistiques générales
├─ 📋 Gestion des réservations
├─ 🏫 État des salles et matériels
└─ 📅 Emplois du temps des enseignants

💡 Essayez de formuler votre demande autrement !
"""
    else:
        return """
❓ Je n'ai pas bien compris votre demande.

🔒 Pour accéder à toutes les fonctionnalités, veuillez vous connecter.
"""