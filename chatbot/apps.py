# chatbot/apps.py
from django.apps import AppConfig
import os

class ChatbotConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'chatbot'
    
    def ready(self):
        """Initialise le service RAG au démarrage de Django"""
        if os.environ.get('RUN_MAIN') or not os.environ.get('DJANGO_AUTO_RELOAD'):
            try:
                from .rag_service import initialize_rag_service
                initialize_rag_service()
            except Exception as e:
                print(f"⚠️  Erreur lors de l'initialisation du service RAG: {e}")