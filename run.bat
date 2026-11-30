@echo off
chcp 65001 >nul
title Сбор вакансий и дашборд

echo.
echo ==============================
echo Шаг 1 из 3: сбор вакансий (Работа России)
echo ==============================
py parser_trudvsem.py
if errorlevel 1 (
    echo ПАРСЕР ЗАВЕРШИЛСЯ С ОШИБКОЙ - дашборд не пересобираю.
    pause
    exit /b 1
)

echo.
echo ==============================
echo Шаг 2 из 3: сборка дашборда
echo ==============================
py build_dashboard.py
if errorlevel 1 (
    echo ДАШБОРД НЕ СОБРАЛСЯ - пуш не делаем.
    pause
    exit /b 1
)

echo.
echo ==============================
echo Шаг 3 из 3: публикация на GitHub
echo ==============================
cd /d "%~dp0"

git add vacancies.csv vacancies.json dashboard.html

git status --porcelain | findstr /r "." >nul
if errorlevel 1 (
    echo Изменений в данных нет - пушить нечего.
    pause
    exit /b 0
)

git commit -m "Обновление данных: %date% %time:~0,5%"
if errorlevel 1 (
    echo Коммит не создался.
    pause
    exit /b 1
)

git push
if errorlevel 1 (
    echo ПУШ НЕ УДАЛСЯ - проверь интернет, данные остались локально.
    pause
    exit /b 1
)

echo.
echo === Готово! Сайт обновится через 1-2 минуты ===
echo https://dmitry-ruzanov.github.io/vacancy-dashboard/dashboard.html
pause
