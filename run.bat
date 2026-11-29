@echo off
title CMInfo
cd /d "%~dp0"

echo ========================================
echo           CMInfo - Iniciando
echo ========================================
echo.

REM Verifica se o Python está instalado
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERRO] Python nao encontrado no PATH.
    echo Instale o Python em https://www.python.org/downloads/
    echo Marque a opcao "Add Python to PATH" na instalacao.
    pause
    exit /b 1
)

REM Instala dependencias se necessario (silencioso)
echo Verificando dependencias...
python -m pip install --quiet --disable-pip-version-check -r requirements.txt
if errorlevel 1 (
    echo.
    echo [AVISO] Falha ao instalar algumas dependencias.
    echo Tentando continuar mesmo assim...
    echo.
)

echo.
echo Abrindo CMInfo...
echo.

python main.py

if errorlevel 1 (
    echo.
    echo [ERRO] O aplicativo encerrou com erro.
    pause
)
