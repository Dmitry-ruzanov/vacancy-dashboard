@echo off
chcp 65001 >nul
title Настройка автосбора вакансий (Работа России)

rem Работает из своей папки, где бы его ни запустили
cd /d "%~dp0"

if not exist "run.bat" (
    echo.
    echo ФАЙЛ run.bat НЕ НАЙДЕН РЯДОМ С ЭТИМ СКРИПТОМ.
    echo Положи setup_task.bat в ту же папку my_parser, где лежат:
    echo   parser_trudvsem.py, build_dashboard.py, run.bat
    pause
    exit /b 1
)

echo ============================================
echo  Регистрирую ежедневный запуск в 09:00
echo ============================================
schtasks /create /tn "VacancyDailyJob" /tr ""%~dp0run.bat"" /sc daily /st 09:00 /f
if errorlevel 1 (
    echo.
echo НЕ УДАЛОСЬ СОЗДАТЬ ЗАДАНИЕ. Попробуй запустить файл правой кнопкой
echo мыши - "Запуск от имени администратора" - и повторить.
    pause
    exit /b 1
)

echo.
echo Проверка: задание в планировщике:
schtasks /query /tn "VacancyDailyJob"

echo.
set /p NOW="Запустить сбор прямо сейчас? (1 - да, Enter - нет): "
if "%NOW%"=="1" call "%~dp0run.bat"

echo.
echo Готово. Каждое утро в 09:00 система сама соберёт вакансии
echo и откроет свежий дашборд. Твоя работа - ноль.
pause
