# chatbot/urls.py
from django.urls import path
from .views import smartplanu_chatbot

app_name = 'chatbot'

urlpatterns = [
    path('api/chatbot/', smartplanu_chatbot, name='smartplanu_chatbot'),
]