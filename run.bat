@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist venv (
    python -m venv venv
)
call venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py setup_site
echo.
echo Sayt manzili: http://gafur-gulom.localhost:8002/
echo Admin yaratish uchun (faqat birinchi marta): python manage.py createsuperuser
python manage.py runserver 8002
