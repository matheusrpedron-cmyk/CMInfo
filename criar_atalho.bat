@echo off
title CMInfo - Criar Atalho
cd /d "%~dp0"

echo Criando atalho na Area de Trabalho...
echo.

set "TARGET=%~dp0run.bat"
set "ICON=%~dp0icon.ico"
set "DESKTOP=%USERPROFILE%\Desktop"
set "SHORTCUT=%DESKTOP%\CMInfo.lnk"
set "PSSCRIPT=%TEMP%\cminfo_atalho.ps1"

REM Escreve o script PowerShell de forma limpa
> "%PSSCRIPT%" echo $ws = New-Object -ComObject WScript.Shell
>> "%PSSCRIPT%" echo $s = $ws.CreateShortcut('%SHORTCUT%')
>> "%PSSCRIPT%" echo $s.TargetPath = '%TARGET%'
>> "%PSSCRIPT%" echo $s.WorkingDirectory = '%~dp0'
>> "%PSSCRIPT%" echo $s.IconLocation = '%ICON%'
>> "%PSSCRIPT%" echo $s.Description = 'CMInfo - Informacoes do Computador'
>> "%PSSCRIPT%" echo $s.Save()

powershell -NoProfile -ExecutionPolicy Bypass -File "%PSSCRIPT%"

del "%PSSCRIPT%" >nul 2>&1

if exist "%SHORTCUT%" (
    echo.
    echo [OK] Atalho criado na Area de Trabalho!
    echo Nome: CMInfo
) else (
    echo.
    echo [ERRO] Nao foi possivel criar o atalho.
    echo Tente executar este arquivo como Administrador.
)

echo.
pause
