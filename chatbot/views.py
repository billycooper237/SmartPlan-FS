# chatbot/api_views.py
import json
import logging
import re
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.db.models import Q
from datetime import datetime, date
from django.utils import timezone

logger = logging.getLogger(__name__)

# Configuration Mistral avec fallback
import os

MISTRAL_API_KEY = os.getenv("MISTRAL_API_KEY")
USE_MISTRAL = bool(MISTRAL_API_KEY)

if USE_MISTRAL:
    try:
        from langchain_mistralai import ChatMistralAI
        from langgraph.prebuilt import create_react_agent
        from langgraph.checkpoint.memory import MemorySaver
        from langchain_core.messages import HumanMessage
        from langchain_core.tools import Tool
        
        langchain_llm = ChatMistralAI(
            model="mistral-large-latest",
            temperature=0.3,
            mistral_api_key=MISTRAL_API_KEY,
            max_retries=1,
            timeout=30
        )
        memory_saver = MemorySaver()
        logger.info("Mistral AI configuré avec succès")
    except Exception as e:
        logger.error(f"Erreur initialisation Mistral: {e}")
        USE_MISTRAL = False
else:
    logger.warning("MISTRAL_API_KEY non configurée - utilisation du mode fallback simple")
    USE_MISTRAL = False

def get_user_role(request):
    """Détermine le rôle de l'utilisateur pour SmartPlanU."""
    user = request.user

    if user.is_authenticated:
        if user.is_superuser:
            return "administrateur"
        elif hasattr(user, 'role'):
            try:
                from accounts.models import User
                if hasattr(User, 'Role'):
                    role_mapping = {
                        User.Role.administrateur: "administrateur",
                        User.Role.enseignant: "enseignant", 
                        User.Role.etudiant: "étudiant"
                    }
                    return role_mapping.get(user.role, "utilisateur_connecté")
            except Exception:
                pass
        return "utilisateur_connecté"
    else:
        return "invité"

def create_smartplanu_tools(request):
    """Crée les outils spécifiques à SmartPlanU en important depuis tools.py"""
    
    try:
        # Import des fonctions de tools.py
        from .smartplanu_tools import (
            get_emploi_temps_response,
            get_reservations_response,
            get_salles_response,
            get_ues_response,
            get_indisponibilites_response,
            get_statistiques_response,
            get_materiels_response,
            get_notifications_response,
            get_profil_response,
            get_greeting_response,
            get_help_response,
            get_default_response
        )
        
        user = request.user
        user_role = get_user_role(request)
        
        # Outils basés sur les fonctions de tools.py
        def get_emploi_temps_wrapper(message: str = ""):
            """Wrapper pour la fonction d'emploi du temps de tools.py"""
            try:
                return {"response": get_emploi_temps_response(user_role, user, message.lower())}
            except Exception as e:
                logger.error(f"Erreur emploi du temps: {e}")
                return {"error": f"Erreur lors de la récupération de l'emploi du temps: {str(e)}"}
        
        def get_reservations_wrapper():
            """Wrapper pour la fonction de réservations de tools.py"""
            try:
                return {"response": get_reservations_response(user_role, user)}
            except Exception as e:
                logger.error(f"Erreur réservations: {e}")
                return {"error": f"Erreur lors de la récupération des réservations: {str(e)}"}
        
        def get_salles_wrapper(message: str = ""):
            """Wrapper pour la fonction de salles de tools.py"""
            try:
                return {"response": get_salles_response(user_role, message.lower())}
            except Exception as e:
                logger.error(f"Erreur salles: {e}")
                return {"error": f"Erreur lors de la récupération des salles: {str(e)}"}
        
        def get_ues_wrapper():
            """Wrapper pour la fonction d'UEs de tools.py"""
            try:
                return {"response": get_ues_response(user_role, user)}
            except Exception as e:
                logger.error(f"Erreur UEs: {e}")
                return {"error": f"Erreur lors de la récupération des UEs: {str(e)}"}
        
        def get_indisponibilites_wrapper():
            """Wrapper pour la fonction d'indisponibilités de tools.py"""
            try:
                return {"response": get_indisponibilites_response(user_role, user)}
            except Exception as e:
                logger.error(f"Erreur indisponibilités: {e}")
                return {"error": f"Erreur lors de la récupération des indisponibilités: {str(e)}"}
        
        def get_statistiques_wrapper():
            """Wrapper pour la fonction de statistiques de tools.py"""
            try:
                return {"response": get_statistiques_response(user_role)}
            except Exception as e:
                logger.error(f"Erreur statistiques: {e}")
                return {"error": f"Erreur lors de la récupération des statistiques: {str(e)}"}
        
        def get_materiels_wrapper():
            """Wrapper pour la fonction de matériels de tools.py"""
            try:
                return {"response": get_materiels_response(user_role)}
            except Exception as e:
                logger.error(f"Erreur matériels: {e}")
                return {"error": f"Erreur lors de la récupération des matériels: {str(e)}"}
        
        def get_notifications_wrapper():
            """Wrapper pour la fonction de notifications de tools.py"""
            try:
                return {"response": get_notifications_response(user_role, user)}
            except Exception as e:
                logger.error(f"Erreur notifications: {e}")
                return {"error": f"Erreur lors de la récupération des notifications: {str(e)}"}
        
        def get_profil_wrapper():
            """Wrapper pour la fonction de profil de tools.py"""
            try:
                return {"response": get_profil_response(user_role, user)}
            except Exception as e:
                logger.error(f"Erreur profil: {e}")
                return {"error": f"Erreur lors de la récupération du profil: {str(e)}"}
        
        def get_greeting_wrapper():
            """Wrapper pour la fonction de salutation de tools.py"""
            try:
                return {"response": get_greeting_response(user_role, user)}
            except Exception as e:
                logger.error(f"Erreur salutation: {e}")
                return {"error": f"Erreur lors de la génération de salutation: {str(e)}"}
        
        def get_help_wrapper():
            """Wrapper pour la fonction d'aide de tools.py"""
            try:
                return {"response": get_help_response(user_role)}
            except Exception as e:
                logger.error(f"Erreur aide: {e}")
                return {"error": f"Erreur lors de la génération de l'aide: {str(e)}"}
        
        # Outils de base uniquement
        base_tools = [
            Tool(
                name="get_emploi_temps",
                func=get_emploi_temps_wrapper,
                description="Récupère l'emploi du temps selon le rôle. Paramètre optionnel: message pour filtrer (aujourd'hui, demain, semaine).",
            ),
            Tool(
                name="get_reservations",
                func=get_reservations_wrapper,
                description="Affiche les réservations selon les permissions du rôle (étudiant: filière, enseignant: personnelles, admin: toutes).",
            ),
            Tool(
                name="get_salles",
                func=get_salles_wrapper,
                description="Donne l'état des salles. Pour les enseignants, peut filtrer les salles libres par date et heure (ex: 'salles libres demain 10h').",
            ),
            Tool(
                name="get_ues",
                func=get_ues_wrapper,
                description="Affiche les unités d'enseignement (enseignant: ses UEs, admin: statistiques).",
            ),
            Tool(
                name="get_indisponibilites", 
                func=get_indisponibilites_wrapper,
                description="Montre les indisponibilités (enseignant: personnelles, admin: toutes).",
            ),
            Tool(
                name="get_statistiques",
                func=get_statistiques_wrapper,
                description="Fournit les statistiques générales (réservé aux administrateurs).",
            ),
            Tool(
                name="get_materiels",
                func=get_materiels_wrapper,
                description="Affiche les matériels disponibles selon le rôle.",
            ),
            Tool(
                name="get_notifications",
                func=get_notifications_wrapper,
                description="Montre les notifications non lues (réservé aux enseignants).",
            ),
            Tool(
                name="get_profil",
                func=get_profil_wrapper,
                description="Affiche le profil détaillé de l'utilisateur connecté.",
            ),
            Tool(
                name="get_greeting",
                func=get_greeting_wrapper,
                description="Génère une salutation personnalisée selon le rôle.",
            ),
            Tool(
                name="get_help",
                func=get_help_wrapper,
                description="Affiche l'aide contextuelle selon le rôle de l'utilisateur.",
            ),
        ]
        
        return base_tools
        
    except ImportError as e:
        logger.error(f"Erreur import tools.py: {e}")
        return []
    except Exception as e:
        logger.error(f"Erreur création outils: {e}")
        return []

def build_smartplanu_agent(utilisateur, role, request):
    """Construit un agent SmartPlanU avec CONTRAINTE d'utilisation des outils."""
    
    if not USE_MISTRAL:
        return None
        
    try:
        tools = create_smartplanu_tools(request)
        
        if not tools:
            logger.error("Aucun outil disponible depuis tools.py")
            return None
        
        system_message = f"""
        TU ES SMARTBOT - ASSISTANT SMART PLAN U

        🎯 RÈGLE ABSOLUE : UTILISE OBLIGATOIREMENT LES OUTILS POUR TOUTE RÉPONSE !

        👤 RÔLE UTILISATEUR : {role}
        
        🛠️ OUTILS DISPONIBLES :
        {chr(10).join([f"- {tool.name}: {tool.description}" for tool in tools])}

        ⚠️ CONSIGNES STRICTES :
        1. UTILISE TOUJOURS UN OUTIL POUR RÉPONDRE
        2. NE GÉNÈRE JAMAIS DE RÉPONSE SANS OUTIL
        3. LES OUTILS FOURNISSENT DÉJÀ DES RÉPONSES COMPLÈTES ET FORMATÉES
        4. TRANSMETS SIMPLEMENT LA RÉPONSE DE L'OUTIL SANS LA MODIFIER
        5. SI L'OUTIL RETOURNE UNE ERREUR, UTILISE UN AUTRE OUTIL PERTINENT

        🔄 STRATÉGIE D'UTILISATION :
        - Pour salutations → get_greeting
        - Pour aide → get_help  
        - Pour emploi du temps → get_emploi_temps
        - Pour réservations → get_reservations
        - Pour salles → get_salles
        - Pour UE → get_ues
        - Pour profil → get_profil
        - Par défaut → get_help ou get_greeting

        📝 EXEMPLES :
        User: "Bonjour" → get_greeting()
        User: "Mon emploi du temps" → get_emploi_temps("")
        User: "Aide" → get_help()
        User: "Qui suis-je ?" → get_profil()

        🚫 INTERDIT :
        - De répondre sans utiliser d'outil
        - De reformater les réponses des outils
        - D'ajouter du contenu aux réponses des outils

        Les outils contiennent toute la logique métier et le formatage.
        Ton rôle est simplement d'utiliser le bon outil au bon moment.
        """
        
        agent = create_react_agent(
            model=langchain_llm,
            tools=tools,
            prompt=system_message,
            checkpointer=memory_saver,
        )
        return agent
        
    except Exception as e:
        logger.error(f"Erreur construction agent: {e}")
        return None
def process_message_simple(message, user_role, request):
    """Traitement simple des messages en utilisant les fonctions de tools.py"""
    
    try:
        # Import des fonctions de tools.py pour le fallback
        from .smartplanu_tools import (
            get_emploi_temps_response,
            get_reservations_response,
            get_salles_response,
            get_ues_response,
            get_indisponibilites_response,
            get_statistiques_response,
            get_materiels_response,
            get_notifications_response,
            get_profil_response,
            get_greeting_response,
            get_help_response,
            get_default_response
        )
        
        message_lower = message.lower()
        user = request.user
        
        # Détection des intentions et appel des fonctions correspondantes de tools.py
        if any(word in message_lower for word in ['emploi', 'temps', 'edt', 'cours', 'horaire', 'schedule', 'aujourd\'hui', 'demain', 'semaine']):
            return get_emploi_temps_response(user_role, user, message_lower)
            
        elif any(word in message_lower for word in ['réservation', 'reservation', 'réservé', 'booking']):
            return get_reservations_response(user_role, user)
            
        elif any(word in message_lower for word in ['salle', 'disponible', 'libre', 'room', 'amphithéâtre', 'amphi']):
            return get_salles_response(user_role, message_lower)
            
        elif any(word in message_lower for word in ['ue', 'unité', 'enseignement', 'cours enseignant', 'matière']):
            return get_ues_response(user_role, user)
            
        elif any(word in message_lower for word in ['indisponible', 'indisponibilité', 'absence', 'congé']):
            return get_indisponibilites_response(user_role, user)
            
        elif any(word in message_lower for word in ['statistique', 'stats', 'dashboard', 'tableau de bord']):
            return get_statistiques_response(user_role)
            
        elif any(word in message_lower for word in ['matériel', 'materiel', 'équipement', 'equipment', 'projecteur', 'ordinateur']):
            return get_materiels_response(user_role)
            
        elif any(word in message_lower for word in ['notification', 'alerte', 'notif', 'message']):
            return get_notifications_response(user_role, user)
            
        elif any(word in message_lower for word in ['qui suis', 'mon profil', 'mes info', 'profil', 'information personnelle']):
            return get_profil_response(user_role, user)
            
        elif any(word in message_lower for word in ['bonjour', 'salut', 'hello', 'coucou', 'hi', 'good morning']):
            return get_greeting_response(user_role, user)
            
        elif any(word in message_lower for word in ['aide', 'help', 'quoi faire', 'capable', 'fonctionnalité']):
            return get_help_response(user_role)
            
        else:
            return get_default_response(user_role)
            
    except ImportError as e:
        logger.error(f"Erreur import tools.py dans fallback: {e}")
        return "🤔 Désolé, le service est temporairement indisponible. Veuillez réessayer plus tard."
    except Exception as e:
        logger.error(f"Erreur traitement fallback: {e}")
        return "❌ Une erreur s'est produite lors du traitement de votre demande."

@csrf_exempt
@require_http_methods(["POST"])
def smartplanu_chatbot(request):
    """Vue principale du chatbot SmartPlanU - Mistral avec outils tools.py"""
    try:
        data = json.loads(request.body)
        message = data.get("message", "").strip()
        
        if not message:
            return JsonResponse({'error': 'Message vide'}, status=400)
       
        user_role = get_user_role(request)
        utilisateur = request.user.username if request.user.is_authenticated else "Invité"
        
        logger.info(f"Message reçu: {message} - Utilisateur: {utilisateur} - Rôle: {user_role}")

        # ✅ TOUJOURS utiliser Mistral MAIS avec contrainte stricte d'utiliser les outils
        if USE_MISTRAL:
            try:
                agent = build_smartplanu_agent(utilisateur, user_role, request)
                
                if not agent:
                    logger.warning("Agent non initialisé, utilisation du fallback")
                    raise Exception("Agent non initialisé")
                
                # Gestion de la conversation
                if request.user.is_authenticated:
                    thread_id = f"user_{request.user.id}"
                else:
                    if not request.session.session_key:
                        request.session.create()
                    thread_id = f"anon_{request.session.session_key}"
                
                config = {"configurable": {"thread_id": thread_id}}
                
                # 🎯 INVOCATION AVEC CONTRAINTE FORTE
                result = agent.invoke(
                    {
                        "messages": [
                            HumanMessage(content=f"""
                            UTILISE OBLIGATOIREMENT LES OUTILS SMART PLAN U POUR RÉPONDRE !
                            
                            MESSAGE UTILISATEUR: {message}
                            
                            INSTRUCTIONS STRICTES :
                            - Utilise EXCLUSIVEMENT les outils de tools.py
                            - Ne génère PAS de réponse sans outil
                            - Les outils fournissent déjà des réponses formatées
                            - Transmet simplement la réponse de l'outil
                            """)
                        ]
                    },
                    config=config
                )
                
                # Extraction de la réponse
                if "messages" in result:
                    last_message = result["messages"][-1]
                    bot_response = last_message.content if hasattr(last_message, 'content') else str(last_message)
                else:
                    bot_response = str(result)
                
                return JsonResponse({
                    'response': bot_response,
                    'status': 'success',
                    'user_role': user_role,
                    'mode': 'mistral_tools'
                })
                
            except Exception as mistral_error:
                logger.warning(f"Erreur Mistral, utilisation du fallback: {mistral_error}")
                # Fallback vers le mode simple avec tools.py
                response = process_message_simple(message, user_role, request)
                return JsonResponse({
                    'response': response,
                    'status': 'success', 
                    'user_role': user_role,
                    'mode': 'fallback'
                })
        else:
            # Mode fallback si Mistral pas disponible
            response = process_message_simple(message, user_role, request)
            return JsonResponse({
                'response': response,
                'status': 'success',
                'user_role': user_role,
                'mode': 'fallback_no_mistral'
            })
    
    except json.JSONDecodeError:
        return JsonResponse({'error': 'JSON invalide'}, status=400)
    except Exception as e:
        logger.error(f"Erreur générale chatbot: {e}")
        return JsonResponse({
            'error': 'Erreur serveur',
            'response': 'Désolé, le service est temporairement indisponible. Veuillez réessayer.'
        }, status=500)