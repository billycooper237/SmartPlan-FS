@echo off
cd C:\Users\GENERAL STORES\Downloads\smartplanu_backend\smartplanu
C:\Users\GENERAL STORES\Downloads\smartplanu_backend\venv\Scripts\python.exe manage.py update_availability
echo Tâche exécutée à %date% %time%
timeout /t 300 /nobreak