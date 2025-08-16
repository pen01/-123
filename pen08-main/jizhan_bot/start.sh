#!/bin/bash

# Telegram 记账机器人启动脚本

echo "🚀 启动 Telegram 记账机器人..."

# 检查Python版本
python_version=$(python3 --version 2>&1 | grep -o '[0-9]\+\.[0-9]\+' | head -1)
required_version="3.8"

if [ "$(printf '%s\n' "$required_version" "$python_version" | sort -V | head -n1)" != "$required_version" ]; then
    echo "❌ Python版本过低，需要Python 3.8+，当前版本: $python_version"
    exit 1
fi

# 检查配置文件
if [ ! -f "config.env" ]; then
    echo "⚠️  配置文件 config.env 不存在"
    if [ -f "config.env.example" ]; then
        echo "📝 请复制 config.env.example 为 config.env 并填入配置"
        cp config.env.example config.env
        echo "✅ 已创建 config.env，请编辑后重新运行"
    else
        echo "❌ 配置模板文件不存在"
    fi
    exit 1
fi

# 检查BOT_TOKEN
if ! grep -q "BOT_TOKEN=.*[^_].*" config.env; then
    echo "❌ 请在 config.env 中配置有效的 BOT_TOKEN"
    exit 1
fi

# 检查ADMIN_USER_ID
if ! grep -q "ADMIN_USER_ID=.*[0-9].*" config.env; then
    echo "❌ 请在 config.env 中配置有效的 ADMIN_USER_ID"
    exit 1
fi

# 检查依赖
echo "📦 检查依赖..."
if [ ! -f "requirements.txt" ]; then
    echo "❌ requirements.txt 不存在"
    exit 1
fi

# 安装依赖（如果需要）
pip3 install -r requirements.txt --quiet

if [ $? -ne 0 ]; then
    echo "❌ 依赖安装失败"
    exit 1
fi

# 创建日志目录
mkdir -p logs

# 设置环境变量
export PYTHONPATH="${PYTHONPATH}:$(pwd)"

echo "✅ 环境检查完成"
echo "🤖 启动机器人..."

# 启动机器人
python3 bot.py

# 检查退出状态
if [ $? -eq 0 ]; then
    echo "✅ 机器人正常退出"
else
    echo "❌ 机器人异常退出，退出码: $?"
    echo "📋 请查看日志文件 bot.log 获取详细信息"
fi 