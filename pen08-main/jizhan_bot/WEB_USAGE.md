# 🌐 Web账单查看系统使用说明

## 概述

现在机器人支持通过Web页面查看详细的账单信息，用户可以直接在浏览器中查看美观的账单页面，而不是仅仅导出文本文件。

## 🎯 主要功能

### ✅ 已实现功能

1. **🌐 Web账单页面**
   - 美观的Bootstrap界面设计
   - 响应式设计，支持手机和电脑
   - 实时数据加载和刷新
   - 详细的统计信息展示

2. **📊 账单详情展示**
   - 群组信息和记账模式
   - 收支统计卡片
   - 交易记录明细列表
   - 净额计算和汇率显示

3. **🔗 机器人集成**
   - 账单命令新增"查看详细账单"按钮
   - 直接跳转到浏览器查看
   - 保持原有导出功能

## 🚀 快速开始

### 1. 安装依赖

```bash
pip install flask>=2.0.0
```

或者更新requirements.txt后安装：

```bash
pip install -r requirements.txt
```

### 2. 启动服务

**方式一：同时启动机器人和Web服务**
```bash
python start_web.py
```

**方式二：分别启动**
```bash
# 终端1 - 启动机器人
python bot.py

# 终端2 - 启动Web服务器
python web_server.py
```

**方式三：仅测试Web服务**
```bash
python test_web.py
```

### 3. 访问Web页面

- **首页**: http://localhost:5000
- **账单页面**: http://localhost:5000/bill/{群组ID}
- **示例**: http://localhost:5000/bill/-1002811295854

## 📱 机器人使用流程

### 原有流程
1. 用户在群组发送 `[账单]`
2. 机器人显示账单信息
3. 点击"📊 导出账单"按钮
4. 账单文本发送到私聊

### 新增流程
1. 用户在群组发送 `[账单]`
2. 机器人显示账单信息
3. **新增**：点击"🌐 查看详细账单"按钮
4. **直接跳转到浏览器**查看美观的账单页面
5. 也可以点击"📊 导出账单"使用原有功能

## 🎨 页面功能

### 首页功能
- 系统介绍和功能说明
- 响应式设计展示
- 演示功能入口

### 账单页面功能
- **实时数据加载**：自动获取最新账单数据
- **统计概览**：入款、下发、修正、净额统计
- **交易明细**：完整的交易记录列表
- **数据导出**：支持导出为文本文件
- **链接分享**：分享账单链接给他人
- **刷新功能**：手动刷新获取最新数据

## ⚙️ 配置说明

### Web服务器URL配置

在 `config.env` 文件中设置：

```env
# 本地测试
WEB_SERVER_URL=http://localhost:5000

# 公网部署示例
WEB_SERVER_URL=https://your-domain.com

# 内网IP示例
WEB_SERVER_URL=http://192.168.1.100:5000
```

### 部署到公网

1. **修改配置**
   ```env
   WEB_SERVER_URL=https://your-domain.com
   ```

2. **修改web_server.py启动参数**
   ```python
   app.run(host='0.0.0.0', port=5000, debug=False)
   ```

3. **使用反向代理**（推荐）
   - Nginx/Apache配置反向代理
   - 配置SSL证书支持HTTPS

## 📋 API接口

### GET /api/bill/{group_id}

获取群组账单数据

**参数**：
- `group_id`: 群组ID
- `session_id`: 可选，指定会话ID

**返回**：
```json
{
  "group_info": {
    "group_id": -1002811295854,
    "group_name": "测试群组",
    "accounting_mode": "GENERAL",
    "mode_name": "通用记账",
    "exchange_rate": 7.2,
    "fee_rate": 0.0
  },
  "records": [...],
  "statistics": {
    "total_deposit": 1000.0,
    "total_withdraw": 500.0,
    "total_correction": 0.0,
    "net_amount": 500.0,
    "deposit_count": 5,
    "withdraw_count": 2,
    "correction_count": 0,
    "total_count": 7
  },
  "generated_at": "2025-01-15 12:30:45"
}
```

## 🔧 技术栈

- **后端**: Flask + SQLite + asyncio
- **前端**: Bootstrap 5 + Font Awesome + Vanilla JS
- **集成**: Python-telegram-bot

## 🐛 故障排除

### 常见问题

1. **Web服务无法启动**
   ```bash
   # 检查端口是否被占用
   netstat -ano | findstr :5000
   
   # 更改端口
   app.run(host='0.0.0.0', port=8080)
   ```

2. **机器人按钮不显示**
   - 检查配置文件中的WEB_SERVER_URL设置
   - 确保Web服务器正在运行

3. **账单数据不显示**
   - 检查群组ID是否正确
   - 确保数据库中有对应的记录
   - 查看浏览器控制台错误信息

4. **移动端显示问题**
   - 页面已经过移动端优化
   - 使用Chrome/Safari等现代浏览器

## 🔮 未来计划

- [ ] 支持账单打印功能
- [ ] 添加图表统计展示
- [ ] 支持多语言界面
- [ ] 添加账单模板自定义
- [ ] 集成二维码分享功能
- [ ] 支持账单评论功能

## 📞 技术支持

如果在使用过程中遇到问题，请：

1. 查看控制台日志
2. 检查网络连接
3. 确认配置文件设置
4. 联系开发者获取支持

---

*更新时间: 2025-01-15* 