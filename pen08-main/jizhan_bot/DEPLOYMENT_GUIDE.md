# 🚀 Telegram记账机器人服务器部署指南

## 📋 服务器配置要求

### 💻 推荐配置
- **CPU**: 1-2核心
- **内存**: 2-4GB RAM  
- **硬盘**: 20-50GB SSD
- **带宽**: 100Mbps
- **操作系统**: Ubuntu 20.04/22.04 LTS

### 💰 预算参考
- **VPS云服务器**: $5-15/月
- **推荐提供商**: 
  - 国外: DigitalOcean, Vultr, Linode
  - 国内: 阿里云, 腾讯云 (需要备案)

## 🛠️ 部署步骤

### 第一步: 服务器基础配置

```bash
# 更新系统
sudo apt update && sudo apt upgrade -y

# 安装基础软件
sudo apt install -y python3 python3-pip python3-venv git nginx ufw

# 配置防火墙
sudo ufw enable
sudo ufw allow ssh
sudo ufw allow 80
sudo ufw allow 443
```

### 第二步: 创建项目用户

```bash
# 创建专用用户
sudo adduser botuser
sudo usermod -aG sudo botuser

# 切换到新用户
su - botuser
```

### 第三步: 部署机器人代码

```bash
# 克隆项目
cd /home/botuser
git clone <您的项目仓库>
cd jizhan_bot

# 创建虚拟环境
python3 -m venv venv
source venv/bin/activate

# 安装依赖
pip install -r requirements.txt
```

### 第四步: 配置环境变量

```bash
# 复制生产环境配置模板
cp config.env.production config.env

# 编辑配置文件
nano config.env
```

**重要配置项:**
```bash
# 修改这些必要项
BOT_TOKEN=您的机器人Token
ADMIN_USER_ID=您的用户ID
WEB_SERVER_URL=https://您的域名.com
SERVER_MODE=production
DEBUG=False
```

### 第五步: 配置Nginx反向代理

```bash
sudo nano /etc/nginx/sites-available/telegram-bot
```

**Nginx配置:**
```nginx
server {
    listen 80;
    server_name 您的域名.com;

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

```bash
# 启用站点
sudo ln -s /etc/nginx/sites-available/telegram-bot /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

### 第六步: 配置SSL证书 (推荐)

```bash
# 安装Certbot
sudo apt install certbot python3-certbot-nginx

# 获取SSL证书
sudo certbot --nginx -d 您的域名.com
```

### 第七步: 创建系统服务

**机器人服务:**
```bash
sudo nano /etc/systemd/system/telegram-bot.service
```

```ini
[Unit]
Description=Telegram Bot Service
After=network-online.target

[Service]
Type=simple
Restart=always
RestartSec=3
User=botuser
WorkingDirectory=/home/botuser/jizhan_bot
ExecStart=/home/botuser/jizhan_bot/venv/bin/python bot.py
Environment=PATH=/home/botuser/jizhan_bot/venv/bin

[Install]
WantedBy=multi-user.target
```

**Web服务:**
```bash
sudo nano /etc/systemd/system/bot-web.service
```

```ini
[Unit]
Description=Bot Web Service
After=network-online.target

[Service]
Type=simple
Restart=always
RestartSec=3
User=botuser
WorkingDirectory=/home/botuser/jizhan_bot
ExecStart=/home/botuser/jizhan_bot/venv/bin/python web_server.py
Environment=PATH=/home/botuser/jizhan_bot/venv/bin

[Install]
WantedBy=multi-user.target
```

**启动服务:**
```bash
sudo systemctl daemon-reload
sudo systemctl enable telegram-bot bot-web
sudo systemctl start telegram-bot bot-web
```

### 第八步: 验证部署

```bash
# 检查服务状态
sudo systemctl status telegram-bot
sudo systemctl status bot-web

# 查看日志
sudo journalctl -u telegram-bot -f
sudo journalctl -u bot-web -f

# 测试网站访问
curl https://您的域名.com
```

## 🔧 配置文件说明

### config.env 主要配置项

| 配置项 | 说明 | 示例 |
|--------|------|------|
| `BOT_TOKEN` | 机器人Token | `123456:ABC-DEF...` |
| `ADMIN_USER_ID` | 管理员用户ID | `123456789` |
| `WEB_SERVER_URL` | Web服务域名 | `https://bot.example.com` |
| `SERVER_MODE` | 运行模式 | `production` |
| `DEBUG` | 调试模式 | `False` |
| `SSL_CERT_PATH` | SSL证书路径 | `/etc/ssl/certs/cert.pem` |
| `SSL_KEY_PATH` | SSL私钥路径 | `/etc/ssl/private/key.pem` |

## 📊 监控和维护

### 日常监控命令
```bash
# 查看服务状态
sudo systemctl status telegram-bot bot-web

# 查看实时日志
sudo journalctl -u telegram-bot -f

# 重启服务
sudo systemctl restart telegram-bot bot-web

# 查看系统资源
htop
df -h
```

### 自动备份脚本
```bash
#!/bin/bash
# 创建备份脚本 /home/botuser/backup.sh

DATE=$(date +%Y%m%d_%H%M%S)
BACKUP_DIR="/home/botuser/backups"
mkdir -p $BACKUP_DIR

# 备份数据库
cp /home/botuser/jizhan_bot/accounting_bot.db $BACKUP_DIR/accounting_bot_$DATE.db

# 清理7天前的备份
find $BACKUP_DIR -name "*.db" -mtime +7 -delete
```

```bash
# 添加到cron任务，每天凌晨2点执行
crontab -e
# 添加: 0 2 * * * /home/botuser/backup.sh
```

## 🆘 常见问题

### 1. 机器人无法访问
- 检查防火墙设置
- 验证Nginx配置
- 查看服务日志

### 2. SSL证书问题
- 确保域名解析正确
- 检查证书是否过期
- 重新申请证书

### 3. 数据库错误
- 检查文件权限
- 确保磁盘空间充足
- 恢复备份数据

## 📞 技术支持

如有问题，请联系: @yizizo

---

**部署完成后，记得在config.env中更新WEB_SERVER_URL为您的实际域名！** 