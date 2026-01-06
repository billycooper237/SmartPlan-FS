from django.http import JsonResponse
from accounts.models import Filiere
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET
import logging


logger = logging.getLogger(__name__)

@csrf_exempt
@require_GET
def get_niveaux_for_filiere(request):
    """API endpoint pour récupérer les niveaux d'une filière"""
    filiere_id = request.GET.get('filiere_id')
    
    logger.info(f"Requête API reçue pour filière_id: {filiere_id}")
    
    if not filiere_id:
        logger.error("Paramètre filiere_id manquant")
        return JsonResponse({'error': 'filiere_id parameter is required'}, status=400)
    
    try:
        filiere = Filiere.objects.get(id=filiere_id)
        logger.info(f"Filière trouvée: {filiere.nom} avec {filiere.nombre_de_niveau} niveaux")
        
        niveaux = [{'value': i, 'label': f'Niveau {i}'} for i in range(1, filiere.nombre_de_niveau + 1)]
        
        return JsonResponse({
            'nombre_niveaux': filiere.nombre_de_niveau,
            'niveaux': niveaux
        })
        
    except Filiere.DoesNotExist:
        logger.error(f"Filière avec ID {filiere_id} non trouvée")
        return JsonResponse({'error': 'Filière non trouvée'}, status=404)
    except ValueError:
        logger.error(f"ID de filière invalide: {filiere_id}")
        return JsonResponse({'error': 'ID de filière invalide'}, status=400)

# ================================ emplois admin ========================

