@echo off
chcp 65001 >nul
title Telegram 记账机器人

echo 🚀 启动 Telegram 记账机器人...

:: 检查Python是否安装
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo ❌ Python未安装或未添加到PATH
    pause
    exit /b 1
)

:: 检查配置文件
if not exist "config.env" (
    echo ⚠️  配置文件 config.env 不存在
    if exist "config.env.example" (
        echo 📝 请复制 config.env.example 为 config.env 并填入配置
        copy "config.env.example" "config.env" >nul
        echo ✅ 已创建 config.env，请编辑后重新运行
    ) else (
        echo ❌ 配置模板文件不存在
    )
    pause
    exit /b 1
)

:: 检查依赖文件
if not exist "requirements.txt" (
    echo ❌ requirements.txt 不存在
    pause
    exit /b 1
)

:: 安装依赖
echo 📦 检查并安装依赖...
pip install -r requirements.txt --quiet
if %errorlevel% neq 0 (
    echo ❌ 依赖安装失败
    pause
    exit /b 1
)

:: 创建日志目录
if not exist "logs" mkdir logs

echo ✅ 环境检查完成
echo 🤖 启动机器人...
echo.

:: 启动机器人
python bot.py

:: 检查退出状态
if %errorlevel% equ 0 (
    echo.
    echo ✅ 机器人正常退出
) else (
    echo.
    echo ❌ 机器人异常退出，退出码: %errorlevel%
    echo 📋 请查看日志文件 bot.log 获取详细信息
)

pause 