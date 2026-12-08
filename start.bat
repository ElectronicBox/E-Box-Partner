@echo off
title E.Box Partner
cd /d "%~dp0"

rem ============================================================
rem  EDIT THE TWO LINES BELOW (right-click this file -> Edit)
rem
rem  EBOX_API_URL = your OpenAI-compatible chat server, e.g.
rem                 https://api.your-provider.com/v1
rem  EBOX_API_KEY = your API key for that server
rem                 (leave EMPTY for local servers without keys)
rem
rem  If you leave both empty, the app auto-discovers a local
rem  OpenAI-compatible server on this PC.
rem ============================================================
set "EBOX_API_URL="
set "EBOX_API_KEY="

py -3 -m eboxpartner.webapp
if errorlevel 1 pause