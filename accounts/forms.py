from django import forms
from django.contrib.auth.forms import UserCreationForm
from .models import User, Filiere
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.forms import UserChangeForm
class LoginForm(forms.Form):
    username = forms.EmailField(
        label="Email",
        widget=forms.EmailInput(
            attrs={
                'class': 'block w-full py-3 pl-12 pr-4 border-gray-300 rounded-lg input-transition focus:ring-0',
                'placeholder': 'exemple@email.com',
                'autofocus': True
            }
        )
    )
    password = forms.CharField(
        label="Mot de passe",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                'class': 'block w-full py-3 pl-12 pr-12 border-gray-300 rounded-lg input-transition focus:ring-0',
                'placeholder': 'Votre mot de passe'
            }
        ),
    )

    def __init__(self, request=None, *args, **kwargs):
        self.request = request
        self.user_cache = None
        super().__init__(*args, **kwargs)

    def clean(self):
        email = self.cleaned_data.get('username')
        password = self.cleaned_data.get('password')

        if email and password:
            self.user_cache = authenticate(self.request, username=email, password=password)
            if self.user_cache is None:
                raise forms.ValidationError("Email ou mot de passe incorrect.")
            elif not self.user_cache.is_active:
                raise forms.ValidationError("Ce compte est inactif.")
        return self.cleaned_data

    def get_user(self):
        return self.user_cache

class SignUpForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = ('first_name', 'last_name', 'email', 'filiere', 'matricule', 'sexe')

    first_name = forms.CharField(
        max_length=100,
        required=True,
        label='Nom',
        widget=forms.TextInput(attrs={
            'placeholder': 'Votre nom', 
            'class': 'block w-full px-4 py-3 border-gray-300 rounded-lg input-transition focus:ring-0'
        })
    )
    last_name = forms.CharField(
        max_length=100,
        required=True,
        label='Prénom',
        widget=forms.TextInput(attrs={
            'placeholder': 'Votre prénom', 
            'class': 'block w-full px-4 py-3 border-gray-300 rounded-lg input-transition focus:ring-0'
        })
    )
    email = forms.EmailField(
        required=True,
        label='Adresse Email',
        widget=forms.EmailInput(attrs={
            'placeholder': 'exemple@email.com', 
            'class': 'block w-full px-4 py-3 border-gray-300 rounded-lg input-transition focus:ring-0'
        })
    )
    filiere = forms.ModelChoiceField(
        queryset=Filiere.objects.all(),
        required=True,
        empty_label="Sélectionnez votre filière",
        label='Filière',
        widget=forms.Select(attrs={
            'class': 'block w-full px-4 py-3 border-gray-300 rounded-lg input-transition focus:ring-0 form-input'
        })
    )
    matricule = forms.CharField(
        max_length=100,
        required=False,
        label='Matricule',
        widget=forms.TextInput(attrs={
            'placeholder': 'Votre matricule (facultatif)', 
            'class': 'block w-full px-4 py-3 border-gray-300 rounded-lg input-transition focus:ring-0'
        })
    )

    sexe = forms.ChoiceField(
        choices=User.sexe.field.choices,
        required=True,
        label='Sexe',
        widget=forms.Select(attrs={
            'class': 'block w-full px-4 py-3 border-gray-300 rounded-lg input-transition focus:ring-0 form-input'
        })
    )

    def save(self, commit=True):
        user = super().save(commit=False)
        user.username = self.cleaned_data['email']
        if commit:
            user.save()
        return user

class AdminSignUpForm(UserCreationForm):
    class Meta:
        model = User
        fields = ('email', 'first_name', 'last_name', 'password1', 'password2')

    def save(self, commit=True):
        user = super().save(commit=False)
        user.is_superuser = True
        user.is_staff = True
        user.role = 'administrateur'
        if commit:
            user.save()
        return user

class UserRoleChangeForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ['role']
        widgets = {
            'role': forms.Select(attrs={
                'class': 'block w-full px-4 py-3 border-gray-300 rounded-lg input-transition focus:ring-0'
            })
        }

class FiliereAdminForm(forms.ModelForm):
    class Meta:
        model = Filiere
        fields = '__all__'

    def clean(self):
        cleaned_data = super().clean()
        print(f"[DEBUG] FiliereAdminForm clean method called.")
        print(f"[DEBUG] Cleaned data: {cleaned_data}")
        return cleaned_data

    def is_valid(self):
        valid = super().is_valid()
        if not valid:
            print(f"[DEBUG] FiliereAdminForm is_valid returned False. Errors: {self.errors.as_json()}")
        return valid

class UserExportForm(forms.Form):
    # Define all possible fields for User model
    ALL_USER_FIELDS = [
        ('id', 'ID'),
        ('email', 'Email'),
        ('first_name', 'Prénom'),
        ('last_name', 'Nom'),
        ('matricule', 'Matricule'),
        ('specialite', 'Spécialité'),
        ('role', 'Rôle'),
        ('is_active', 'Actif'),
        ('filiere__nom', 'Filière'), # Use filiere__nom for display
        ('sexe', 'Sexe'),
        ('derniere_indisponibilite', 'Dernière Indisponibilité'),
        ('disponible', 'Disponible'),
    ]

    fields_to_export = forms.MultipleChoiceField(
        choices=ALL_USER_FIELDS,
        widget=forms.CheckboxSelectMultiple,
        required=False,
        label="Sélectionnez les colonnes à exporter"
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Set initial choices for fields_to_export based on ALL_USER_FIELDS
        self.fields['fields_to_export'].initial = [field[0] for field in self.ALL_USER_FIELDS]
        
class CustomUserChangeForm(UserChangeForm):
    class Meta:
        model = User
        fields = '__all__'
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        # Personnaliser le widget de la photo
        self.fields['photo'].widget = forms.FileInput(attrs={
            'accept': 'image/*',
            'class': 'photo-upload-input',
            'onchange': 'previewPhoto(this)'
        })
        
        # Ajouter des classes Bootstrap aux champs
        for field_name, field in self.fields.items():
            if field_name not in ['photo', 'password']:
                field.widget.attrs.update({'class': 'form-control'})

MODE_CHOICES = (
    ('reservation', 'Reservation'),
    ('emplois', 'Emplois'),
)

RESERVATION_RESULT_CHOICES = (
    ('success', 'Message de succès (réservation réalisée)'),
    ('failure', 'Message d\'échec (réservation non réalisée)'),
)

class BulkEmailForm(forms.Form):
    mode = forms.ChoiceField(choices=MODE_CHOICES, widget=forms.RadioSelect, initial='reservation')
    recipients = forms.MultipleChoiceField(choices=(), widget=forms.CheckboxSelectMultiple, required=False)
    subject = forms.CharField(max_length=255)
    body = forms.CharField(widget=forms.Textarea(attrs={'rows':6}))
    reservation_result = forms.ChoiceField(choices=RESERVATION_RESULT_CHOICES, required=False,
                                           help_text="Option visible si mode=reservation")
    # we'll fill recipients choices dynamically in the view