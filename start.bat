@echo off
cd /d "%~dp0"
if not exist node_modules\three\build\three.module.js call npm.cmd install --no-audit --no-fund
if not exist node_modules\three\build\three.module.js exit /b 1
start "" http://127.0.0.1:4173
node server.mjs
pause
