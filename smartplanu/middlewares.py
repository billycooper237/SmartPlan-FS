# middleware.py
from django.shortcuts import redirect
from django.urls import reverse
import hashlib

class SimpleAntiSharingMiddleware:
    """
    Middleware simple contre le partage de liens
    Version légère qui ne bloque pas les actions backend
    """
    
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Seulement pour les utilisateurs connectés
        if request.user.is_authenticated:
            
            # Générer une empreinte simple
            user_agent = request.META.get('HTTP_USER_AGENT', 'unknown')[:50]
            fingerprint = hashlib.md5(
                f"{request.user.id}_{user_agent}".encode()
            ).hexdigest()
            
            # Vérifier l'empreinte stockée
            stored_fingerprint = request.session.get('browser_id')
            
            if stored_fingerprint and stored_fingerprint != fingerprint:
                # Navigateur différent détecté - déconnexion
                from django.contrib.auth import logout
                logout(request)
                return redirect(reverse('accounts:login') + '?security_alert=true')
            
            # Stocker la nouvelle empreinte si nécessaire
            if not stored_fingerprint:
                request.session['browser_id'] = fingerprint
        
        # Continuer normalement
        return self.get_response(request)