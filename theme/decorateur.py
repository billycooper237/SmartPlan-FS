from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from functools import wraps
from accounts.models import User

def admin_required(view_func):
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if request.user.is_authenticated and (request.user.role == User.Role.administrateur or request.user.is_superuser):
            return view_func(request, *args, **kwargs)
        raise PermissionDenied("Accès réservé aux administrateurs")
    return _wrapped_view

def teacher_required(view_func):
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if request.user.is_authenticated and request.user.role == User.Role.enseignant:
            return view_func(request, *args, **kwargs)
        raise PermissionDenied("Accès réservé aux enseignants")
    return _wrapped_view

def student_required(view_func):
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if request.user.is_authenticated and request.user.role == User.Role.etudiant:
            return view_func(request, *args, **kwargs)
        raise PermissionDenied("Accès réservé aux étudiants")
    return _wrapped_view