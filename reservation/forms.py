from django import forms
from .models import Salle

class SalleForm(forms.ModelForm):
    class Meta:
        model = Salle
        fields = ['nom', 'type_salle', 'capacite', 'campus', 'disponibilite', 'horaire_ouverture', 'horaire_fermeture']
