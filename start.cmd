@echo off
rem Start MatchIQ: double-click this file (or run start.cmd in a terminal).
rem Runs start.ps1 without changing Windows' script policy (the permission applies to this run only).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start.ps1"
if errorlevel 1 pause
