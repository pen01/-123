import os
from dotenv import load_dotenv

# 加载环境变量
load_dotenv('config.env')

class Config:
    # Telegram Bot配置
    BOT_TOKEN = os.getenv('BOT_TOKEN')
    ADMIN_USER_ID = int(os.getenv('ADMIN_USER_ID', 0))
    
    # 数据库配置
    DATABASE_URL = os.getenv('DATABASE_URL', 'sqlite:///accounting_bot.db')
    
    # Web服务器配置
    WEB_SERVER_URL = os.getenv('WEB_SERVER_URL', 'http://localhost:5000')
    WEB_SERVER_PORT = int(os.getenv('WEB_SERVER_PORT', 5000))
    WEB_SERVER_HOST = os.getenv('WEB_SERVER_HOST', '0.0.0.0')
    
    # SSL配置
    SSL_CERT_PATH = os.getenv('SSL_CERT_PATH')
    SSL_KEY_PATH = os.getenv('SSL_KEY_PATH')
    
    # 服务器环境配置
    SERVER_MODE = os.getenv('SERVER_MODE', 'development')
    
    # API配置
    OKX_API_KEY = os.getenv("OKX_API_KEY", "")
    OKX_SECRET_KEY = os.getenv("OKX_SECRET_KEY", "")
    OKX_PASSPHRASE = os.getenv("OKX_PASSPHRASE", "")
    
    BINANCE_API_KEY = os.getenv('BINANCE_API_KEY')
    BINANCE_SECRET_KEY = os.getenv('BINANCE_SECRET_KEY')
    
    COINGECKO_API_KEY = os.getenv('COINGECKO_API_KEY')
    
    # 区块链API配置
    TRON_GRID_API_KEY = os.getenv('TRON_GRID_API_KEY')
    ETHERSCAN_API_KEY = os.getenv('ETHERSCAN_API_KEY')
    BSC_SCAN_API_KEY = os.getenv('BSC_SCAN_API_KEY')
    POLYGON_API_KEY = os.getenv('POLYGON_API_KEY')
    ARBITRUM_API_KEY = os.getenv('ARBITRUM_API_KEY')
    OPTIMISM_API_KEY = os.getenv('OPTIMISM_API_KEY')
    AVALANCHE_API_KEY = os.getenv('AVALANCHE_API_KEY')
    FANTOM_API_KEY = os.getenv('FANTOM_API_KEY')
    SOLANA_API_KEY = os.getenv('SOLANA_API_KEY')
    TON_API_KEY = os.getenv('TON_API_KEY')
    
    # 其他配置
    DEBUG = os.getenv('DEBUG', 'False').lower() == 'true'
    LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')
    
    # 默认汇率设置
    DEFAULT_EXCHANGE_RATE = 7.0
    MIN_EXCHANGE_RATE = 1.0
    MAX_EXCHANGE_RATE = float('inf')  # 无上限
    
    # 手续费设置
    DEFAULT_FEE_RATE = 0.0
    
    # 报备编号长度
    REPORT_ID_LENGTH = 12
    
    # 支持的区块链
    SUPPORTED_CHAINS = [
        'TRON', 'ETHEREUM', 'BSC', 'TON', 'POLYGON', 
        'ARBITRUM', 'OPTIMISM', 'AVALANCHE', 'FANTOM', 'SOLANA'
    ]
    
    # 记账模式
    ACCOUNTING_MODES = {
        'GENERAL': '通用记账',
        'GAME': '游戏记账', 
        'RMB': '人民币记账',
        'USDT': 'USDT记账'
    }
    
    # 语言设置
    SUPPORTED_LANGUAGES = ['zh', 'en']
    DEFAULT_LANGUAGE = 'zh'
    
    # 支持的币种列表
    SUPPORTED_COINS = [
        "BTC", "ETH", "USDT", "BNB", "XRP", 
        "SOL", "ADA", "DOGE", "TRX", "MATIC"
    ]
    
    @classmethod
    def validate(cls):
        """验证必要的配置项"""
        if not cls.BOT_TOKEN:
            raise ValueError("BOT_TOKEN is required")
        if not cls.ADMIN_USER_ID:
            raise ValueError("ADMIN_USER_ID is required")
        return True 