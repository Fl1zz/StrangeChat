@echo off
title StrangeChat Server
echo ========================================
echo   LAUNCHING THE STRANGECHAT SERVER
echo ========================================
echo.

:: Requesting a port
set /p port="Enter the port (Enter for 8765): "
if "%port%"=="" set port=8765

echo.
echo Starting the server on the port %port%...
echo.

py server.py %port%

pause