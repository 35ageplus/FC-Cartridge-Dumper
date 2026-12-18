@echo off
setlocal
cd /d "%~dp0"
set "PROJECT=%CD%\hardware\FC60_RevB.kicad_pro"
if not defined FC60_TOOLS set "FC60_TOOLS=%CD%\..\FC-Cartridge-Dumper.local\tools"
if exist "%FC60_TOOLS%\kicad\bin\kicad.exe" goto portable
if exist "%ProgramFiles%\KiCad\9.0\bin\kicad.exe" (
    "%ProgramFiles%\KiCad\9.0\bin\kicad.exe" "%PROJECT%"
    exit /b
)
where kicad.exe >nul 2>nul
if errorlevel 1 (
    echo Install KiCad or open hardware\FC60_RevB.kicad_pro from KiCad.
    pause
    exit /b 1
)
kicad.exe "%PROJECT%"
exit /b
:portable
set "KICAD_CONFIG_HOME=%FC60_TOOLS%\kicad-settings"
set "KICAD_DOCUMENTS_HOME=%FC60_TOOLS%\kicad-docs"
set "KICAD_CACHE_HOME=%FC60_TOOLS%\kicad-cache"
set "KICAD9_TEMPLATE_DIR=%FC60_TOOLS%\kicad\share\kicad\template"
set "FONTCONFIG_PATH=%FC60_TOOLS%\kicad\etc\fonts"
set "FONTCONFIG_FILE=%FC60_TOOLS%\kicad\etc\fonts\fonts.conf"
"%FC60_TOOLS%\kicad\bin\kicad.exe" "%PROJECT%"
if errorlevel 1 pause
