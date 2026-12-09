@echo off
chcp 65001 >nul
title Plataforma Green AI - Motor de Arranque
color 0A

echo =======================================================
echo       INICIANDO PLATAFORMA INTEGRAL GREEN AI
echo =======================================================
echo.

cd /d "%~dp0"

:: 1. Verifica si Streamlit ya está instalado en el Python del sistema (tu PC)
python -c "import streamlit" >nul 2>&1
if %errorlevel%==0 (
    echo Entorno local detectado. Iniciando servidor...
    python -m streamlit run "código\dashboard_green_ai.py"
    pause
    exit /b
)

:: 2. Si no está instalado (PC de tus compañeros), usa o crea el venv
if not exist "venv\Scripts\streamlit.exe" (
    echo Configurando entorno por primera vez...
    echo Instalando librerias necesarias (puede tardar 2-3 minutos)...
    echo.
    python -m venv venv
    venv\Scripts\python.exe -m pip install --upgrade pip
    venv\Scripts\python.exe -m pip install -r requirements.txt
    echo.
)

echo Conectando con MongoDB y levantando el servidor local...
venv\Scripts\python.exe -m streamlit run "código\dashboard_green_ai.py"

pause