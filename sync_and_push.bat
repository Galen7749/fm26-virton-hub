@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ==================================================
echo   FM26 Companion Hub - Auto Sync and Deploy
echo ==================================================

if not exist "venv\Scripts\python.exe" (
    echo [ERROR] Python venv not found in I:\fm26-virton-hub\venv
    pause
    exit /b 1
)

echo [1/4] Running scripts\sync_all.py (takes ~90s to parse FM save, please wait)...
.\venv\Scripts\python.exe scripts\sync_all.py
if %errorlevel% neq 0 (
    echo [ERROR] sync_all.py failed!
    pause
    exit /b %errorlevel%
)

echo.
echo [2/4] Running npm run build ...
cd /d "%~dp0\web"
call npm run build
if %errorlevel% neq 0 (
    echo [ERROR] npm run build failed!
    pause
    exit /b %errorlevel%
)

echo.
echo [3/4] Committing and pushing to origin main ...
cd /d "%~dp0"
git add .
git reset -- .git_commit_msg.tmp >nul 2>&1
git diff --cached --quiet
if %errorlevel% equ 0 (
    echo [INFO] No changes to commit on main.
    if exist ".git_commit_msg.tmp" del /q ".git_commit_msg.tmp"
) else (
    if exist ".git_commit_msg.tmp" (
        git commit -F ".git_commit_msg.tmp"
        del /q ".git_commit_msg.tmp"
    ) else (
        powershell -NoProfile -Command "git commit -m '🔧 chore: 自动同步 FM 存档数据'"
    )
    if %errorlevel% neq 0 (
        echo [ERROR] git commit failed!
        pause
        exit /b %errorlevel%
    )
    git push origin main
    if %errorlevel% neq 0 (
        echo [ERROR] git push origin main failed!
        pause
        exit /b %errorlevel%
    )
)

echo.
echo [4/4] Deploying dist to origin gh-pages ...
git worktree prune >nul 2>&1
if exist "_gh_pages_tmp" rmdir /s /q "_gh_pages_tmp"
git worktree add _gh_pages_tmp gh-pages
if %errorlevel% neq 0 (
    echo [WARN] Failed to add gh-pages worktree, skipping gh-pages deploy.
    goto :done
)
powershell -NoProfile -Command "Get-ChildItem '_gh_pages_tmp' -Force | Where-Object { $_.Name -ne '.git' -and $_.Name -ne '.nojekyll' } | Remove-Item -Recurse -Force; Copy-Item -Path 'web\dist\*' -Destination '_gh_pages_tmp\' -Recurse -Force; if (!(Test-Path '_gh_pages_tmp\.nojekyll')) { New-Item -ItemType File '_gh_pages_tmp\.nojekyll' | Out-Null }"
cd /d "%~dp0\_gh_pages_tmp"
git add -A
git diff --cached --quiet
if %errorlevel% equ 0 (
    echo [INFO] No changes on gh-pages.
) else (
    powershell -NoProfile -Command "git commit -m '🔧 chore: 自动发布最新构建产物至 GitHub Pages'"
    git push origin gh-pages
)
cd /d "%~dp0"
git worktree remove _gh_pages_tmp --force

:done
echo.
echo [OK] All steps completed successfully!
pause
