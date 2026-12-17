
@echo off
setlocal EnableExtensions

title FreeCAD - SpacePilotTrayBridge Installation

rem ==================================================
rem Konfiguration
rem ==================================================

set "QUELLE=%~dp0SpacePilotTrayBridge"
set "BASIS=%APPDATA%\FreeCAD"

set /a OK=0
set /a FEHLER=0
set /a GEFUNDEN=0

echo.
echo ================================================
echo   FreeCAD - SpacePilotTrayBridge Installation
echo ================================================
echo.

rem ==================================================
rem Quellverzeichnis pruefen
rem ==================================================

if not exist "%QUELLE%\InitGui.py" (
    echo FEHLER: InitGui.py nicht gefunden!
    echo Quelle: "%QUELLE%"
    goto ende
)

rem ==================================================
rem FreeCAD Basisverzeichnis pruefen
rem ==================================================

if not exist "%BASIS%\" (
    echo FEHLER: FreeCAD-Ordner nicht gefunden!
    echo Pfad: "%BASIS%"
    goto ende
)

echo Quelle: "%QUELLE%"
echo Ziel:   "%BASIS%"
echo.

rem ==================================================
rem Alle FreeCAD Versionsordner durchlaufen
rem ==================================================

for /d %%V in ("%BASIS%\v*") do (
    if exist "%%~fV\" (
        set /a GEFUNDEN+=1
        call :kopieren "%%~fV"
    )
)

rem ==================================================
rem Ergebnis
rem ==================================================

echo.
echo ================================================
echo Installation abgeschlossen
echo ================================================
echo Gefundene Versionen : %GEFUNDEN%
echo Erfolgreich         : %OK%
echo Fehler              : %FEHLER%
echo.

if %GEFUNDEN%==0 (
    echo Keine FreeCAD-Versionsordner gefunden.
)

if not %FEHLER%==0 (
    echo ACHTUNG: Es sind Fehler aufgetreten!
)

goto ende


rem ==================================================
rem Installationsroutine
rem ==================================================

:kopieren

set "VERSION=%~1"
set "ZIEL=%VERSION%\Mod\SpacePilotTrayBridge"

echo Pruefe: "%VERSION%"

rem Mod-Verzeichnis erstellen

if not exist "%VERSION%\Mod\" (
    mkdir "%VERSION%\Mod" 2>nul
)

if not exist "%VERSION%\Mod\" (
    echo FEHLER: Mod-Verzeichnis konnte nicht erstellt werden.
    set /a FEHLER+=1
    exit /b 1
)

rem Modul kopieren

xcopy "%QUELLE%\*" "%ZIEL%\" /E /I /Y /Q >nul

if errorlevel 1 (
    echo FEHLER beim Kopieren: "%ZIEL%"
    set /a FEHLER+=1
) else (
    echo OK: "%ZIEL%"
    set /a OK+=1
)

exit /b 0


rem ==================================================
rem Ende
rem ==================================================

:ende
echo.
pause
endlocal
