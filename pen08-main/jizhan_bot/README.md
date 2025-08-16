# Telegram 记账机器人

一个功能完整的 Telegram 记账机器人，支持多种记账模式、报备管理、区块链地址监控等功能。

## 功能特性

### 私聊功能
- **📊 开始记账**: 引导用户将机器人添加到群组
- **👁 地址监控**: 监控 TRON/Ethereum/BSC/TON 地址变化
- **📈 最新汇率**: 实时查询 USDT、BTC 等币种汇率
- **📋 我的报备**: 查看个人报备统计和历史
- **🔍 查询ID**: 查询用户、群组、频道ID
- **👤 联系开发者**: 一键联系技术支持

### 群组功能
- **多种记账模式**: 通用记账、游戏记账、人民币记账、USDT记账
- **完整记账流程**: 入款/下发记录、汇率设置、账单统计
- **报备管理系统**: 订单创建、确认、结算完整流程
- **🧮 计算器功能**: 群内数学运算，支持加减乘除
- **💱 汇率转换**: 智能识别z100/100u格式，实时OKX汇率转换
- **权限管理**: 超级管理员、操作员分级权限
- **操作日志**: 详细记录所有关键操作

### 技术特性
- **异步处理**: 基于 asyncio 的高性能异步架构
- **多数据源**: 支持 OKX、币安、CoinGecko 等多个汇率源
- **区块链集成**: 支持 TRON、Ethereum、BSC、TON 地址查询
- **数据持久化**: SQLite 数据库存储，支持并发访问
- **错误处理**: 完善的异常处理和错误恢复机制

## 快速开始

### 1. 环境要求
- Python 3.8+
- Telegram Bot Token

### 2. 安装依赖
```bash
pip install -r requirements.txt
```

### 3. 配置环境变量
复制 `config.env.example` 为 `config.env` 并填入必要配置：

```env
# Telegram Bot配置
BOT_TOKEN=your_bot_token_here
ADMIN_USER_ID=your_admin_user_id_here

# 数据库配置
DATABASE_URL=sqlite:///accounting_bot.db

# API配置（可选）
OKX_API_KEY=your_okx_api_key_here
COINGECKO_API_KEY=your_coingecko_api_key_here
TRON_GRID_API_KEY=your_tron_grid_api_key_here
```

### 4. 获取 Bot Token
1. 在 Telegram 中找到 [@BotFather](https://t.me/BotFather)
2. 发送 `/newbot` 命令创建新机器人
3. 按提示设置机器人名称和用户名
4. 获取 Bot Token 并填入配置文件

### 5. 获取管理员用户ID
1. 在 Telegram 中找到 [@userinfobot](https://t.me/userinfobot)
2. 发送任意消息获取您的用户ID
3. 将用户ID填入 `ADMIN_USER_ID` 配置项

### 6. 启动机器人
```bash
python bot.py
```

或使用启动脚本：
```bash
chmod +x start.sh
./start.sh
```

## 使用指南

### 私聊使用
1. 向机器人发送 `/start` 开始使用
2. 点击菜单按钮选择相应功能
3. 按照提示完成操作

### 群组使用
1. 将机器人添加到群组并设为管理员
2. 首位使用 `[开始记账]` 的用户将成为超级管理员
3. 使用 `[模式]` 选择记账模式
4. 开始记账操作

### 记账模式说明

#### 通用记账模式
- 适用于一般充值/提款场景
- 支持汇率设置和自动计算
- 命令：`+金额`（入款）、`-金额`（下发）

#### 游戏记账模式  
- 适用于游戏点数兑换场景
- 概念：上分/下分，盈利统计
- 命令：`+金额`（上分）、`-金额`（下分）

#### 人民币记账模式
- 所有金额以人民币为单位
- 适用于人民币交易场景

#### USDT记账模式
- 所有金额以USDT为单位
- 自动换算人民币显示
- 命令：`+100u`、`-50u`

### 报备功能使用

1. **获取模板**：发送 `[报备模版]`
2. **填写报备**：按模板格式填写信息
3. **确认订单**：做单人点击"成员确认"
4. **管理员结算**：管理员点击"结算订单"

### 地址监控使用

1. 点击 "👁 地址监控"
2. 选择 "📝 添加地址"
3. 选择区块链类型
4. 输入地址和别名
5. 系统将自动监控地址变化

## 命令参考

### 群组命令
- `[模式]` - 选择记账模式
- `[开始记账]` - 开始记账会话
- `[暂停记账]` - 暂停当前会话
- `[重新记账]` - 重置并开始新会话
- `[设置汇率 7.2]` - 设置汇率
- `[设置操作人]` - 添加操作员（需回复用户消息）
- `[移除操作人]` - 移除操作员
- `[账单]` - 查看当前账单
- `[报备模版]` - 获取报备模板
- `[全部报备]` - 查看群组报备
- `[撤回入款]` / `[撤回下发]` - 撤销最后操作
- `[删除账单]` - 删除当前模式的所有账单数据
- `[开启计算器]` - 开启计算器功能
- `[关闭计算器]` - 关闭计算器功能

### 记账命令
- `+100` - 入款100（按当前汇率）
- `+100/7.2` - 入款100（按指定汇率7.2）
- `-50` - 下发50
- `+100u` - USDT模式入款
- `-50u/7.0` - USDT模式下发（指定汇率）

### 计算器命令
- `100+10` - 计算加法（结果：110）
- `190-50` - 计算减法（结果：140）
- `100*3` - 计算乘法（结果：300）
- `100/4` - 计算除法（结果：25）
- `(100+50)*2` - 复杂运算（结果：300）

### 汇率转换命令
- `z100` - 将100人民币转换为USDT（实时汇率）
- `Z50.5` - 将50.5人民币转换为USDT
- `100u` - 将100USDT转换为人民币
- `50.5U` - 将50.5USDT转换为人民币

## 配置说明

### 必需配置
- `BOT_TOKEN`: Telegram Bot Token
- `ADMIN_USER_ID`: 管理员用户ID

### 可选配置
- `OKX_API_KEY`: OKX交易所API密钥（汇率查询）
- `BINANCE_API_KEY`: 币安API密钥
- `COINGECKO_API_KEY`: CoinGecko API密钥
- `TRON_GRID_API_KEY`: TronGrid API密钥（TRON地址查询）
- `ETHERSCAN_API_KEY`: Etherscan API密钥（以太坊地址查询）
- `BSC_SCAN_API_KEY`: BSCScan API密钥（BSC地址查询）
- `TON_API_KEY`: TON API密钥（TON地址查询）

## 数据库结构

机器人使用 SQLite 数据库存储数据，主要表结构：

- `users` - 用户信息
- `groups` - 群组配置
- `accounting_records` - 记账记录
- `reports` - 报备订单
- `monitored_addresses` - 监控地址
- `operation_logs` - 操作日志

## 部署建议

### 本地测试
```bash
python bot.py
```

### 生产部署
1. 使用虚拟环境
2. 配置 systemd 服务
3. 设置日志轮转
4. 定期备份数据库

### Docker 部署
```dockerfile
FROM python:3.9-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
CMD ["python", "bot.py"]
```

## 数据库迁移

如果您已经有现有的数据库并需要使用新的计算器功能，请运行迁移脚本：

```bash
python migrate_database.py
```

该脚本会：
- 自动备份您的现有数据库
- 添加计算器功能所需的字段
- 验证迁移结果

## 故障排除

### 常见问题
1. **机器人无响应**：检查 Token 是否正确
2. **权限错误**：确保机器人是群组管理员
3. **计算器开启失败**：运行 `python migrate_database.py` 迁移数据库
3. **汇率获取失败**：检查网络连接和API配置
4. **数据库错误**：检查文件权限和磁盘空间

### 日志查看
```bash
tail -f bot.log
```

### 重置数据库
```bash
rm accounting_bot.db
python bot.py  # 会自动重新创建
```

## 安全建议

1. **保护 Token**：不要将 Bot Token 提交到版本控制
2. **限制权限**：只给必要的用户操作权限
3. **定期备份**：定期备份数据库文件
4. **监控日志**：定期检查错误日志
5. **更新依赖**：及时更新依赖包

## 开发指南

### 项目结构
```
├── bot.py              # 主程序
├── config.py           # 配置管理
├── database.py         # 数据库操作
├── api_clients.py      # API客户端
├── utils.py            # 工具函数
├── handlers/           # 处理器模块
│   ├── __init__.py
│   ├── private_handlers.py
│   └── group_handlers.py
├── requirements.txt    # 依赖列表
└── README.md          # 说明文档
```

### 扩展功能
1. 继承相应的处理器类
2. 添加新的命令处理器
3. 更新数据库结构（如需要）
4. 注册新的处理器

### 贡献代码
1. Fork 项目
2. 创建功能分支
3. 提交更改
4. 发起 Pull Request

## 许可证

MIT License

## 支持

如有问题或建议，请：
1. 查看文档和常见问题
2. 检查 GitHub Issues
3. 联系开发者

---

**注意**：本机器人仅供学习和合法用途使用，请遵守当地法律法规。 