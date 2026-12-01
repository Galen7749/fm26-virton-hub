@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ==================================================
echo   FM26 Companion Hub - 一键全自动同步与发布
echo ==================================================

if not exist "venv\Scripts\python.exe" (
    echo [错误] 未找到 Python 虚拟环境，请检查 I:\fm26-virton-hub\venv
    pause
    exit /b 1
)

echo [1/4] 运行 Python 零 AI 全自动存档同步脚本...
.\venv\Scripts\python.exe scripts\sync_all.py
if %errorlevel% neq 0 (
    echo [错误] 数据同步或 Sanity Check 失败，已中止！
    pause
    exit /b %errorlevel%
)

echo.
echo [2/4] 编译前端项目校验 0 报错...
cd /d "%~dp0\web"
call npm run build
if %errorlevel% neq 0 (
    echo [错误] 前端编译失败，已中止提交！
    pause
    exit /b %errorlevel%
)

echo.
echo [3/4] 提交并推送源码到 GitHub (origin main)...
cd /d "%~dp0"
git add .
git commit -m "chore: auto sync FM save"
if %errorlevel% neq 0 (
    echo [提示] main 分支没有新的文件变更需要提交，跳过 commit。
) else (
    git push origin main
    if %errorlevel% neq 0 (
        echo [错误] git push origin main 失败，请检查网络或权限！
        pause
        exit /b %errorlevel%
    )
)

echo.
echo [4/4] 部署最新构建产物到 GitHub Pages (origin gh-pages)...
if exist "_gh_pages_tmp" rmdir /s /q "_gh_pages_tmp"
git worktree add _gh_pages_tmp gh-pages
if %errorlevel% neq 0 (
    echo [警告] 无法创建 gh-pages worktree，跳过线上页面部署。
    goto :done
)
powershell -NoProfile -Command "Get-ChildItem '_gh_pages_tmp' -Force | Where-Object { $_.Name -ne '.git' -and $_.Name -ne '.nojekyll' } | Remove-Item -Recurse -Force; Copy-Item -Path 'web\dist\*' -Destination '_gh_pages_tmp\' -Recurse -Force; if (!(Test-Path '_gh_pages_tmp\.nojekyll')) { New-Item -ItemType File '_gh_pages_tmp\.nojekyll' | Out-Null }"
cd /d "%~dp0\_gh_pages_tmp"
git add -A
git commit -m "deploy: auto sync FM save"
if %errorlevel% equ 0 (
    git push origin gh-pages
) else (
    echo [提示] gh-pages 无新增变更，跳过推送。
)
cd /d "%~dp0"
git worktree remove _gh_pages_tmp --force

:done
echo.
echo ✅ 全流程同步、编译与推送 (main + gh-pages) 全部完成！
pause
