"""
Configuration des URLs principales pour SmartPlanU
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.views.generic import RedirectView
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
import json
# Import your custom admin site


def api_health_check(request):
    """Point de contrôle de santé de l'API"""
    return JsonResponse({
        'status': 'healthy',
        'service': 'SmartPlanU Backend',
        'version': '1.0.0'
    })


@csrf_exempt
@require_http_methods(["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"])
def api_cors_handler(request):
    """Gestionnaire CORS pour les requêtes API"""
    if request.method == 'OPTIONS':
        response = JsonResponse({'status': 'ok'})
        response['Access-Control-Allow-Origin'] = '*'
        response['Access-Control-Allow-Methods'] = 'GET, POST, PUT, DELETE, PATCH, OPTIONS'
        response['Access-Control-Allow-Headers'] = 'Content-Type, Authorization, X-Requested-With'
        return response
    return JsonResponse({'error': 'Method not allowed'}, status=405)


from django.urls import path, include
from reservation.views import custom_permission_denied
handler403 = custom_permission_denied
handler404 = 'reservation.views.handler404'
handler500 = 'reservation.views.handler500'


urlpatterns = [
    # ==================== ADMINISTRATION ====================
    #path('jet/', include('jet.urls')),
    #path('jet/dashboard/', include('jet.dashboard.urls', 'jet-dashboard')),
    path('admin/', admin.site.urls),
    #path('admin/', admin.site.urls),
    path('i18n/', include('django.conf.urls.i18n')),
    
    # ==================== AUTHENTIFICATION SOCIALE ====================
    path('accounts/', include(('accounts.urls', 'accounts'), namespace='accounts')),

    # ==================== PAGE D'ACCUEIL ====================
    path('', include('theme.urls')),

    
    # ==================== APPLICATIONS ====================
    path('emploi-du-temps/', include(('emploi_du_temps.urls', 'emplois'))),
    path('reservations/', include(('reservation.urls', 'reservation'), namespace='reservation')),
    path('chatbot/', include(('chatbot.urls', 'chatbot'))),
    #path('dashboard/', include('dashboard.urls')),
    
    # ==================== API GLOBALE ====================
    #path('api/health/', api_health_check, name='api_health_check'),
    #path('api/cors/', api_cors_handler, name='api_cors_handler'),
    
    # ==================== API VERSIONNEE ====================
    #path('api/v1/accounts/', include('accounts.urls')),
    #path('api/v1/emploi-du-temps/', include('emploi_du_temps.urls')),
    #path('api/v1/reservations/', include('reservation.urls')),
    #path('api/v1/chatbot/', include('chatbot.urls')),
    #path('api/v1/dashboard/', include('dashboard.urls')),
    
    # ==================== AUTHENTIFICATION API ====================
    #path('api-auth/', include('rest_framework.urls')),
]

# Configuration pour servir les fichiers média et statiques en développement
#if settings.DEBUG:
#    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
#    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)