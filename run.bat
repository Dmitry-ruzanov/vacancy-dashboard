@echo off
title Vacancy parser and dashboard

echo.
echo ==============================
echo Step 1 of 3: parsing vacancies (Trudvsem)
echo ==============================
py parser_trudvsem.py
if errorlevel 1 (
    echo PARSER FAILED - dashboard not rebuilt.
    pause
    exit /b 1
)

echo.
echo ==============================
echo Step 2 of 3: building dashboard
echo ==============================
py build_dashboard.py
if errorlevel 1 (
    echo DASHBOARD BUILD FAILED - no push.
    pause
    exit /b 1
)

echo.
echo ==============================
echo Step 3 of 3: publishing to GitHub
echo ==============================
cd /d "%~dp0"
git pull --rebase --autostash origin main
if errorlevel 1 (
    echo PULL FAILED - check internet, nothing pushed.
    pause
    exit /b 1
)
git add vacancies.csv dashboard.html

git status --porcelain | findstr /r "." >nul
if errorlevel 1 (
    echo No data changes - nothing to push.
    pause
    exit /b 0
)

git commit -m "Auto data update"
if errorlevel 1 (
    echo Commit failed.
    pause
    exit /b 1
)

git push
if errorlevel 1 (
    echo PUSH FAILED - check internet, data kept locally.
    pause
    exit /b 1
)

echo.
echo === Done! Site will update in 1-2 minutes ===
echo https://dmitry-ruzanov.github.io/vacancy-dashboard/dashboard.html
pause
