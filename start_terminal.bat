@echo off
cd /d "%~dp0"
py -3 -m eboxpartner %*
if errorlevel 1 pause