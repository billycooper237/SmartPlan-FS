from django.core.management.base import BaseCommand
from django.utils import timezone
from reservation.models import Reservation, Salle, Materiel
from emploi_du_temps.models import Emplois
from datetime import time

class Command(BaseCommand):
    help = 'Met à jour les disponibilités des salles et matériels'
    
    def convertir_horaire_vers_heure(self, horaire_str):
        # [Garder la même fonction de conversion]
        try:
            horaire_clean = horaire_str.replace(' ', '').replace('H', 'h').lower()
            if '-' in horaire_clean:
                parties = horaire_clean.split('-')
                if len(parties) != 2:
                    return None, None
                debut, fin = parties
            else:
                return None, None

            if 'h' in debut:
                h_debut, m_debut = debut.split('h')
                heure_debut = int(h_debut) if h_debut else 0
                minute_debut = int(m_debut) if m_debut else 0
            else:
                heure_debut = int(debut)
                minute_debut = 0

            if 'h' in fin:
                h_fin, m_fin = fin.split('h')
                heure_fin = int(h_fin) if h_fin else 0
                minute_fin = int(m_fin) if m_fin else 0
            else:
                heure_fin = int(fin)
                minute_fin = 0

            if not (0 <= heure_debut < 24 and 0 <= minute_debut < 60 and
                    0 <= heure_fin < 24 and 0 <= minute_fin < 60):
                return None, None

            return time(heure_debut, minute_debut), time(heure_fin, minute_fin)

        except Exception as e:
            self.stdout.write(self.style.WARNING(f"❌ Erreur conversion horaire '{horaire_str}': {e}"))
            return None, None

    def handle(self, *args, **options):
        self.stdout.write("🔄 Début de la mise à jour des disponibilités...")
        
        now = timezone.localtime()
        today = now.date()
        current_time = now.time()

        # Afficher l'heure actuelle pour debug
        self.stdout.write(f"⏰ Heure actuelle: {current_time}")
        self.stdout.write(f"📅 Date actuelle: {today}")

        # 1. Remettre tout disponible par défaut et réinitialiser les quantités réservées
        self.stdout.write("📋 Réinitialisation des statuts et quantités réservées...")
        
        # Réinitialiser les statuts
        salles_count = Salle.objects.update(statut=Salle.StatutSalle.DISPONIBLE)
        materiels_count = Materiel.objects.update(statut=Materiel.StatutMateriel.DISPONIBLE)
        
        # Réinitialiser les quantités réservées à 0
        materiels_reset_count = Materiel.objects.update(quantite_reservee=0)
        
        self.stdout.write(f"   ✅ {salles_count} salles réinitialisées")
        self.stdout.write(f"   ✅ {materiels_count} matériels réinitialisés")
        self.stdout.write(f"   ✅ {materiels_reset_count} quantités réservées réinitialisées")

        # 2. Vérifier les emplois du temps
        self.stdout.write("📅 Vérification des emplois du temps...")
        emplois = Emplois.objects.filter(date=today)
        self.stdout.write(f"   📊 {emplois.count()} emplois trouvés pour aujourd'hui")
        
        for emploi in emplois:
            self.stdout.write(f"   🔍 Emploi: {emploi.horaire} - Salle: {emploi.salle}")
            
            heure_debut, heure_fin = self.convertir_horaire_vers_heure(emploi.horaire)
            self.stdout.write(f"   ⏱️  Converti: {heure_debut} - {heure_fin}")
            
            if heure_debut and heure_fin:
                self.stdout.write(f"   🕒 Comparaison: {heure_debut} <= {current_time} < {heure_fin}")
                
                if heure_debut <= current_time < heure_fin:
                    if emploi.salle:
                        emploi.salle.statut = Salle.StatutSalle.INDISPONIBLE
                        emploi.salle.save()
                        self.stdout.write(f"   🚫 Salle {emploi.salle.nom} marquée indisponible")
                else:
                    self.stdout.write("   ⏩ Pas dans la plage horaire")
            else:
                self.stdout.write("   ❌ Conversion horaire échouée")

        # 3. Vérifier les réservations
        self.stdout.write("📖 Vérification des réservations...")
        reservations = Reservation.objects.filter(date_reservation=today)
        self.stdout.write(f"   📊 {reservations.count()} réservations trouvées pour aujourd'hui")
        
        for res in reservations:
            self.stdout.write(f"   🔍 Réservation: {res.heure_debut} - {res.heure_fin} - Salle: {res.salle}")
            self.stdout.write(f"   🕒 Comparaison: {res.heure_debut} <= {current_time} < {res.heure_fin}")
            
            if res.heure_debut <= current_time < res.heure_fin:
                if res.salle:
                    res.salle.statut = Salle.StatutSalle.RESERVEE
                    res.salle.save()
                    self.stdout.write(f"   🔴 Salle {res.salle.nom} marquée réservée")
                
                # Mettre à jour les quantités réservées pour chaque matériel
                for m in res.materiels_reserves.all():
                    # Pour chaque matériel réservé, on réserve 1 unité
                    quantite_demandee = 1
                    quantite_disponible = m.quantite - m.quantite_reservee
                    
                    if quantite_demandee <= quantite_disponible:
                        m.quantite_reservee += quantite_demandee
                        m.statut = Materiel.StatutMateriel.RESERVE if m.quantite_reservee > 0 else Materiel.StatutMateriel.DISPONIBLE
                        m.save()
                        self.stdout.write(f"   🔴 Matériel {m.nom}: {quantite_demandee} unité(s) réservée(s)")
                    else:
                        self.stdout.write(f"   ⚠️  Matériel {m.nom}: quantité demandée ({quantite_demandee}) > disponible ({quantite_disponible})")
            else:
                self.stdout.write("   ⏩ Pas dans la plage horaire")

        self.stdout.write(
            self.style.SUCCESS(f'✅ Processus terminé à {now}')
        )