@echo off
chcp 65001 >nul
title Установщик Python 3.11 и библиотек
color 0A

setlocal enabledelayedexpansion

echo ================================================
echo      Установка Python 3.11 и библиотек
echo ================================================
echo.

:: Создание временной директории
set "TEMP_DIR=%TEMP%\python_install_%RANDOM%"
mkdir "%TEMP_DIR%" 2>nul

:: Поиск Python 3.11 (сокращенная версия для наглядности)
echo Поиск Python 3.11...
set "PYTHON_CMD="

:: Проверка через py лаунчер (самый надежный способ)
py --list > "%TEMP_DIR%\py_versions.txt" 2>nul
findstr /i "3.11" "%TEMP_DIR%\py_versions.txt" >nul
if !errorlevel! equ 0 (
    echo Python 3.11 доступен через py лаунчер
    set "PYTHON_CMD=py -3.11"
    goto :python_found
)

:: Проверка стандартных мест установки
if exist "C:\Python311\python.exe" set "PYTHON_CMD=C:\Python311\python.exe"
if exist "C:\Program Files\Python311\python.exe" set "PYTHON_CMD=C:\Program Files\Python311\python.exe"
if exist "%LOCALAPPDATA%\Programs\Python\Python311\python.exe" set "PYTHON_CMD=%LOCALAPPDATA%\Programs\Python\Python311\python.exe"

if defined PYTHON_CMD goto :python_found

:: Если Python не найден
echo Python 3.11 не найден.
echo.
echo Скачайте и установите Python 3.11 с официального сайта:
echo https://www.python.org/downloads/release/python-3119/
echo.
echo ВАЖНО: При установке ОБЯЗАТЕЛЬНО отметьте галочку "Add Python to PATH"
echo.
start https://www.python.org/downloads/release/python-3119/
pause
exit /b 1

:python_found
echo.
echo Используется: %PYTHON_CMD%
%PYTHON_CMD% --version
echo.

:: ========== РЕШЕНИЕ ПРОБЛЕМЫ С PIP ==========
echo.
echo ===== РЕШЕНИЕ ПРОБЛЕМЫ С PIP =====
echo.

:: Способ 1: Использование python -m pip (работает всегда)
echo Проверка pip через python -m pip...
%PYTHON_CMD% -m pip --version >nul 2>&1
if !errorlevel! equ 0 (
    echo pip доступен через "python -m pip"
    set "PIP_CMD=%PYTHON_CMD% -m pip"
    goto :pip_ok
)

:: Способ 2: Если pip не работает, устанавливаем его
echo pip не найден. Установка pip...

:: Скачивание get-pip.py
echo Скачивание get-pip.py...
powershell -Command "[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -Uri https://bootstrap.pypa.io/get-pip.py -OutFile '%TEMP_DIR%\get-pip.py'"

if not exist "%TEMP_DIR%\get-pip.py" (
    echo Ошибка при скачивании!
    pause
    exit /b 1
)

:: Установка pip
%PYTHON_CMD% "%TEMP_DIR%\get-pip.py"

:: Проверка
%PYTHON_CMD% -m pip --version >nul 2>&1
if !errorlevel! equ 0 (
    echo pip успешно установлен
    set "PIP_CMD=%PYTHON_CMD% -m pip"
    goto :pip_ok
) else (
    echo Ошибка установки pip!
    pause
    exit /b 1
)

:pip_ok
echo.
echo ===== ИНСТРУКЦИЯ ДЛЯ POWERSHELL =====
echo.
echo В PowerShell НЕ ИСПОЛЬЗУЙТЕ просто "pip"
echo Вместо этого используйте:
echo    py -3.11 -m pip [команда]
echo.
echo Например:
echo    py -3.11 -m pip install numpy
echo    py -3.11 -m pip list
echo.
echo ===== ПРОДОЛЖАЕМ УСТАНОВКУ =====
echo.

:: Обновление pip
echo Обновление pip...
%PIP_CMD% install --upgrade pip
echo.

:: Установка библиотек
echo Установка библиотек...
set LIBRARIES=sounddevice numpy pillow pyaudio pydub scipy pynacl
py -3.11 -m pip install websockets==12.0

for %%i in (%LIBRARIES%) do (
    echo Установка %%i...
    %PIP_CMD% install %%i
    if !errorlevel! neq 0 (
        echo [ОШИБКА] %%i
        if "%%i"=="pyaudio" (
            echo.
            echo PyAudio требует доп. компоненты. Скачайте wheel с:
            echo https://www.lfd.uci.edu/~gohlke/pythonlibs/#pyaudio
        )
    ) else (
        echo [OK] %%i
    )
    echo.
)

:: Проверка Tkinter
echo Проверка Tkinter...
%PYTHON_CMD% -c "import tkinter; print('Tkinter OK')" 2>nul && echo [OK] Tkinter || echo [WARN] Tkinter не найден
echo.

:: Финальная проверка
echo ================================================
echo      УСТАНОВКА ЗАВЕРШЕНА
echo ================================================
echo.
echo В PowerShell используйте:
echo    py -3.11 -m pip list
echo.
echo Для проверки:
echo    %PYTHON_CMD% -c "import websockets, sounddevice, numpy, PIL; print('OK')"
echo.

:: Создание памятки
echo Создание файла-памятки...
(
echo ===== ИНСТРУКЦИЯ ДЛЯ POWERSHELL =====
echo.
echo В PowerShell НЕ ИСПОЛЬЗУЙТЕ "pip" напрямую
echo.
echo ПРАВИЛЬНАЯ КОМАНДА:
echo    py -3.11 -m pip [команда]
echo.
echo Примеры:
echo    py -3.11 -m pip install numpy
echo    py -3.11 -m pip uninstall numpy
echo    py -3.11 -m pip list
echo    py -3.11 -m pip freeze ^> requirements.txt
echo.
echo ===== УСТАНОВЛЕННЫЕ БИБЛИОТЕКИ =====
) > "%USERPROFILE%\Desktop\PIP_INSTRUCTION.txt"

%PIP_CMD% list >> "%USERPROFILE%\Desktop\PIP_INSTRUCTION.txt"

echo Инструкция сохранена на рабочем столе: PIP_INSTRUCTION.txt
echo.

:: Очистка
rmdir /s /q "%TEMP_DIR%" 2>nul

pause