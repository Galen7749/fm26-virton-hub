@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ==================================================
echo   FM26 Companion Hub - 一键全自动同步与发布
echo ==================================================

echo [1/3] 运行 Python 零 AI 全自动存档同步脚本...
.\venv\Scripts\python.exe scripts\sync_all.py
if %errorlevel% neq 0 (
    echo [错误] 数据同步或 Sanity Check 失败，已中止！
    exit /b %errorlevel%
)

echo.
echo [2/3] 编译前端项目校验 0 报错...
cd /d "%~dp0\web"
call npm run build
if %errorlevel% neq 0 (
    echo [错误] 前端编译失败，已中止提交！
    exit /b %errorlevel%
)

echo.
echo [3/3] 提交并推送到 GitHub (origin main)...
cd /d "%~dp0"
git add .
git commit -m "chore: auto sync FM save"
if %errorlevel% neq 0 (
    echo [提示] 没有新的文件变更需要提交，跳过 commit。
) else (
    git push origin main
    if %errorlevel% neq 0 (
        echo [错误] git push 失败，请检查网络或权限！
        exit /b %errorlevel%
    )
)

echo.
echo ✅ 一键同步与发布完成！
pause
