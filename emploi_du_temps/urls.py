from django.urls import path
from .views import get_niveaux_for_filiere

app_name = 'emploi_du_temps'

urlpatterns = [
    path('api/get_niveaux_for_filiere/', get_niveaux_for_filiere, name='get_niveaux_for_filiere'),
]