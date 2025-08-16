import aiohttp
import asyncio
import json
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime
import hashlib
import hmac
import base64
import time
from config import Config

logger = logging.getLogger(__name__)


class RateLimiter:
    """API调用频率限制器"""
    def __init__(self, calls_per_second: float = 1.0):
        self.calls_per_second = calls_per_second
        self.last_call_time = 0
        
    async def wait(self):
        """等待到下次可以调用的时间"""
        now = time.time()
        time_since_last_call = now - self.last_call_time
        min_interval = 1.0 / self.calls_per_second
        
        if time_since_last_call < min_interval:
            await asyncio.sleep(min_interval - time_since_last_call)
        
        self.last_call_time = time.time()


class ExchangeRateAPI:
    """增强版汇率查询API客户端"""
    
    def __init__(self):
        self.session = None
        self.okx_base_url = "https://www.okx.com"
        self.binance_base_url = "https://api.binance.com"
        self.coingecko_base_url = "https://api.coingecko.com/api/v3"
        
        # 添加频率限制器
        self.rate_limiter = RateLimiter(calls_per_second=0.5)  # 每2秒最多1次调用
        
        # 支持的币种和对应的CoinGecko ID
        self.coin_mapping = {
            "BTC": "bitcoin",
            "ETH": "ethereum", 
            "USDT": "tether",
            "BNB": "binancecoin",
            "XRP": "ripple",
            "SOL": "solana",
            "ADA": "cardano",
            "DOGE": "dogecoin",
            "TRX": "tron",
            "MATIC": "polygon"
        }
        
        # OKX P2P交易对
        self.okx_p2p_pairs = [
            "BTC-CNY", "ETH-CNY", "USDT-CNY", "BNB-CNY", "XRP-CNY",
            "SOL-CNY", "ADA-CNY", "DOGE-CNY", "TRX-CNY", "MATIC-CNY"
        ]
    
    async def _get_session(self):
        """获取aiohttp会话"""
        if self.session is None:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=15),
                headers={'User-Agent': 'Telegram Accounting Bot/2.0'}
            )
        return self.session
    
    async def close(self):
        """关闭会话"""
        if self.session:
            await self.session.close()
            self.session = None
    
    async def _safe_api_call(self, func, *args, **kwargs):
        """安全的API调用，带重试机制"""
        max_retries = 3
        for attempt in range(max_retries):
            try:
                await self.rate_limiter.wait()
                return await func(*args, **kwargs)
            except asyncio.TimeoutError:
                logger.warning(f"API调用超时，第{attempt + 1}次重试")
                if attempt == max_retries - 1:
                    raise
                await asyncio.sleep(2 ** attempt)  # 指数退避
            except Exception as e:
                logger.warning(f"API调用失败: {e}，第{attempt + 1}次重试")
                if attempt == max_retries - 1:
                    raise
                await asyncio.sleep(2 ** attempt)
        
    async def get_okx_spot_prices(self) -> Dict[str, float]:
        """获取OKX现货价格"""
        try:
            session = await self._get_session()
            url = f"{self.okx_base_url}/api/v5/market/tickers"
            params = {"instType": "SPOT"}
            
            async with session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    prices = {}
                    
                    for item in data.get('data', []):
                        inst_id = item.get('instId', '')
                        if inst_id.endswith('-USDT'):
                            symbol = inst_id.replace('-USDT', '')
                            if symbol in self.coin_mapping:
                                last_price = float(item.get('last', 0))
                                if last_price > 0:
                                    prices[symbol] = last_price
                    
                    return prices
                else:
                    logger.warning(f"OKX现货价格获取失败: {response.status}")
                    return {}
        except Exception as e:
            logger.error(f"获取OKX现货价格失败: {e}")
            return {}
    
    async def get_okx_p2p_prices(self) -> Dict[str, Dict[str, float]]:
        """获取OKX P2P买卖价格"""
        try:
            session = await self._get_session()
            p2p_prices = {}
            
            # 重要币种优先
            priority_symbols = ['USDT', 'BTC', 'ETH', 'BNB', 'TRX']
            
            for symbol in priority_symbols:
                try:
                    await asyncio.sleep(0.5)  # 增加延迟
                    
                    url = f"{self.okx_base_url}/v3/c2c/tradingOrders/books"
                    buy_params = {
                        "quoteCurrency": "CNY",
                        "baseCurrency": symbol,
                        "side": "buy",
                        "paymentMethod": "all"
                    }
                    
                    async with session.get(url, params=buy_params) as response:
                        if response.status == 200:
                            data = await response.json()
                            if data.get('data') and data['data'].get('buy'):
                                buy_orders = data['data']['buy']
                                if buy_orders:
                                    buy_price = float(buy_orders[0].get('price', 0))
                                    
                                    # 获取卖出价格
                                    sell_params = buy_params.copy()
                                    sell_params['side'] = 'sell'
                                    
                                    await asyncio.sleep(0.5)
                                    async with session.get(url, params=sell_params) as sell_response:
                                        if sell_response.status == 200:
                                            sell_data = await sell_response.json()
                                            if sell_data.get('data') and sell_data['data'].get('sell'):
                                                sell_orders = sell_data['data']['sell']
                                                if sell_orders:
                                                    sell_price = float(sell_orders[0].get('price', 0))
                                                    
                                                    if buy_price > 0 and sell_price > 0:
                                                        p2p_prices[symbol] = {
                                                            'buy': buy_price,
                                                            'sell': sell_price
                                                        }
                except Exception as e:
                    logger.warning(f"获取{symbol} P2P价格失败: {e}")
                    continue
            
            return p2p_prices
        except Exception as e:
            logger.error(f"获取OKX P2P价格失败: {e}")
            return {}

    async def get_alipay_wechat_prices(self) -> Dict[str, Dict[str, float]]:
        """获取支付宝微信买入卖出价格"""
        try:
            session = await self._get_session()
            payment_prices = {}
            
            # 支持的币种 - 减少数量以避免频率限制
            supported_coins = ['USDT', 'BTC', 'ETH', 'BNB', 'TRX']
            
            # 模拟获取不同支付方式价格
            for symbol in supported_coins:
                url = f"{self.okx_base_url}/v3/c2c/tradingOrders/books"
                
                coin_payment_data = {
                    'alipay_buy': 0, 'alipay_sell': 0,
                    'wechat_buy': 0, 'wechat_sell': 0,
                    'bank_buy': 0, 'bank_sell': 0
                }
                
                # 获取各种支付方式的价格
                payment_methods = ['alipay', 'wechat', 'bank']
                
                for method in payment_methods:
                    try:
                        await asyncio.sleep(1.0)  # 增加延迟到1秒
                        
                        # 获取买入价格
                        params = {
                            "quoteCurrency": "CNY",
                            "baseCurrency": symbol,
                            "side": "buy",
                            "paymentMethod": method
                        }
                        
                        async with session.get(url, params=params) as response:
                            if response.status == 200:
                                data = await response.json()
                                if data.get('data') and data['data'].get('buy'):
                                    buy_orders = data['data']['buy']
                                    if buy_orders:
                                        buy_price = float(buy_orders[0].get('price', 0))
                                        coin_payment_data[f'{method}_buy'] = buy_price
                        
                        await asyncio.sleep(0.5)
                        # 获取卖出价格
                        params['side'] = 'sell'
                        async with session.get(url, params=params) as response:
                            if response.status == 200:
                                data = await response.json()
                                if data.get('data') and data['data'].get('sell'):
                                    sell_orders = data['data']['sell']
                                    if sell_orders:
                                        sell_price = float(sell_orders[0].get('price', 0))
                                        coin_payment_data[f'{method}_sell'] = sell_price
                        
                    except Exception as e:
                        logger.warning(f"获取{symbol} {method}价格失败，使用模拟价格: {e}")
                        # 如果API调用失败，使用基于基础价格的模拟价格
                        rates = await self.get_comprehensive_rates()
                        if rates and rates.get('coins') and symbol in rates['coins']:
                            base_price = rates['coins'][symbol].get('cny_price', 0)
                            if base_price > 0:
                                # 不同支付方式的价格差异（模拟）
                                if method == 'alipay':
                                    coin_payment_data['alipay_buy'] = base_price * 0.998
                                    coin_payment_data['alipay_sell'] = base_price * 1.002
                                elif method == 'wechat':
                                    coin_payment_data['wechat_buy'] = base_price * 0.997
                                    coin_payment_data['wechat_sell'] = base_price * 1.003
                                elif method == 'bank':
                                    coin_payment_data['bank_buy'] = base_price * 0.999
                                    coin_payment_data['bank_sell'] = base_price * 1.001
                
                # 如果获取到了任何价格数据，就添加到结果中
                if any(price > 0 for price in coin_payment_data.values()):
                    payment_prices[symbol] = coin_payment_data
                
                # 避免请求过于频繁
                await asyncio.sleep(0.5)
            
            return payment_prices
        except Exception as e:
            logger.error(f"获取支付宝微信价格失败: {e}")
            return {}
    
    async def get_coingecko_prices(self) -> Dict[str, float]:
        """获取CoinGecko价格（CNY）"""
        try:
            session = await self._get_session()
            coin_ids = ','.join(self.coin_mapping.values())
            url = f"{self.coingecko_base_url}/simple/price"
            params = {
                "ids": coin_ids,
                "vs_currencies": "cny,usd"
            }
            
            async with session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    prices = {}
                    for symbol, coin_id in self.coin_mapping.items():
                        if coin_id in data and 'cny' in data[coin_id]:
                            prices[symbol] = {
                                'cny': data[coin_id]['cny'],
                                'usd': data[coin_id].get('usd', 0)
                            }
                    return prices
        except Exception as e:
            logger.error(f"获取CoinGecko价格失败: {e}")
        return {}
    
    async def get_comprehensive_rates(self) -> Dict[str, Any]:
        """获取综合汇率信息"""
        try:
            # 并发获取各种价格数据
            tasks = [
                self.get_okx_spot_prices(),
                self.get_okx_p2p_prices(), 
                self.get_coingecko_prices(),
                self.get_alipay_wechat_prices()
            ]
            
            spot_prices, p2p_prices, cg_prices, payment_prices = await asyncio.gather(*tasks)
            
            # 汇总数据
            comprehensive_data = {
                "timestamp": datetime.now().isoformat(),
                "source": "OKX + CoinGecko",
                "coins": {}
            }
            
            for symbol in self.coin_mapping.keys():
                coin_data = {
                    "symbol": symbol,
                    "name": self._get_coin_name(symbol),
                    "spot_price_usdt": spot_prices.get(symbol, 0),
                    "cny_price": 0,
                    "usd_price": 0,
                    "p2p_buy": 0,
                    "p2p_sell": 0,
                    "change_24h": 0
                }
                
                # CoinGecko价格数据
                if symbol in cg_prices:
                    coin_data["cny_price"] = cg_prices[symbol].get('cny', 0)
                    coin_data["usd_price"] = cg_prices[symbol].get('usd', 0)
                
                # P2P价格数据
                if symbol in p2p_prices:
                    coin_data["p2p_buy"] = p2p_prices[symbol].get('buy', 0)
                    coin_data["p2p_sell"] = p2p_prices[symbol].get('sell', 0)
                
                # 支付宝微信价格数据
                if symbol in payment_prices:
                    coin_data["alipay_buy"] = payment_prices[symbol].get('alipay_buy', 0)
                    coin_data["alipay_sell"] = payment_prices[symbol].get('alipay_sell', 0)
                    coin_data["wechat_buy"] = payment_prices[symbol].get('wechat_buy', 0)
                    coin_data["wechat_sell"] = payment_prices[symbol].get('wechat_sell', 0)
                    coin_data["bank_buy"] = payment_prices[symbol].get('bank_buy', 0)
                    coin_data["bank_sell"] = payment_prices[symbol].get('bank_sell', 0)
                
                comprehensive_data["coins"][symbol] = coin_data
            
            return comprehensive_data
            
        except Exception as e:
            logger.error(f"获取综合汇率失败: {e}")
            return {}
    
    def _get_coin_name(self, symbol: str) -> str:
        """获取币种中文名称"""
        names = {
            "BTC": "比特币",
            "ETH": "以太坊",
            "USDT": "泰达币", 
            "BNB": "币安币",
            "XRP": "瑞波币",
            "SOL": "索拉纳",
            "ADA": "艾达币",
            "DOGE": "狗狗币",
            "TRX": "波场币",
            "MATIC": "多边形"
        }
        return names.get(symbol, symbol)
    
    async def convert_cny_to_crypto(self, cny_amount: float, symbol: str) -> Dict[str, Any]:
        """人民币转换为加密货币"""
        try:
            rates = await self.get_comprehensive_rates()
            if not rates or symbol not in rates.get("coins", {}):
                return {"error": "无法获取汇率数据"}
            
            coin_data = rates["coins"][symbol]
            cny_price = coin_data.get("cny_price", 0)
            
            if cny_price <= 0:
                return {"error": f"无法获取{symbol}的人民币价格"}
            
            crypto_amount = cny_amount / cny_price
            
            return {
                "cny_amount": cny_amount,
                "crypto_amount": crypto_amount,
                "symbol": symbol,
                "rate": cny_price,
                "timestamp": rates["timestamp"]
            }
        except Exception as e:
            logger.error(f"CNY转{symbol}失败: {e}")
            return {"error": "转换失败"}
    
    async def convert_crypto_to_cny(self, crypto_amount: float, symbol: str) -> Dict[str, Any]:
        """加密货币转换为人民币"""
        try:
            rates = await self.get_comprehensive_rates()
            if not rates or symbol not in rates.get("coins", {}):
                return {"error": "无法获取汇率数据"}
            
            coin_data = rates["coins"][symbol]
            cny_price = coin_data.get("cny_price", 0)
            
            if cny_price <= 0:
                return {"error": f"无法获取{symbol}的人民币价格"}
            
            cny_amount = crypto_amount * cny_price
            
            return {
                "crypto_amount": crypto_amount,
                "cny_amount": cny_amount,
                "symbol": symbol,
                "rate": cny_price,
                "timestamp": rates["timestamp"]
            }
        except Exception as e:
            logger.error(f"{symbol}转CNY失败: {e}")
            return {"error": "转换失败"}

    # 保留原有的兼容性方法
    async def get_current_rate(self, coin: str = "USDT", currency: str = "CNY") -> Dict[str, Any]:
        """获取当前汇率（兼容旧版本）"""
        if coin == "USDT" and currency == "CNY":
            rates = await self.get_comprehensive_rates()
            if rates and "USDT" in rates.get("coins", {}):
                usdt_data = rates["coins"]["USDT"]
                return {
                    "rate": usdt_data.get("cny_price", 7.2),
                    "source": "CoinGecko + OKX",
                    "timestamp": rates["timestamp"]
                }
        
        return {
            "rate": 7.2,
            "source": "Default",
            "timestamp": datetime.now().isoformat()
        }

# 创建全局实例
exchange_rate_api = ExchangeRateAPI()

class BlockchainAPI:
    """区块链查询API客户端"""
    
    def __init__(self):
        self.session = None
        # API URLs
        self.tron_grid_url = "https://api.trongrid.io"
        self.etherscan_url = "https://api.etherscan.io/api"
        self.bscscan_url = "https://api.bscscan.com/api"
        self.polygonscan_url = "https://api.polygonscan.com/api"
        self.arbiscan_url = "https://api.arbiscan.io/api"
        self.optimism_url = "https://api-optimistic.etherscan.io/api"
        self.snowtrace_url = "https://api.snowtrace.io/api"
        self.ftmscan_url = "https://api.ftmscan.com/api"
        self.solana_url = "https://api.mainnet-beta.solana.com"
        self.ton_center_url = "https://toncenter.com/api/v2"
    
    async def _get_session(self):
        """获取aiohttp会话"""
        if self.session is None:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=15),
                headers={'User-Agent': 'Telegram Accounting Bot'}
            )
        return self.session
    
    async def close(self):
        """关闭会话"""
        if self.session:
            await self.session.close()
            self.session = None
    
    async def get_tron_balance(self, address: str) -> Optional[Dict[str, Any]]:
        """获取TRON地址余额"""
        try:
            # 验证地址格式
            if not self.validate_address(address, "TRON"):
                logger.error(f"TRON地址格式无效: {address}")
                return None
                
            session = await self._get_session()
            
            # 设置请求头
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                'Accept': 'application/json'
            }
            if Config.TRON_GRID_API_KEY:
                headers["TRON-PRO-API-KEY"] = Config.TRON_GRID_API_KEY
            
            # 获取TRX余额 - 使用多个API端点作为备用
            api_endpoints = [
                f"{self.tron_grid_url}/v1/accounts/{address}",
                f"https://apilist.tronscanapi.com/api/account?address={address}",
                f"https://api.trongrid.io/v1/accounts/{address}"
            ]
            
            account_data = None
            for i, api_url in enumerate(api_endpoints):
                try:
                    # 对于非官方API，不使用API密钥
                    request_headers = headers.copy()
                    if i > 0 and "TRON-PRO-API-KEY" in request_headers:
                        del request_headers["TRON-PRO-API-KEY"]
                    
                    timeout = aiohttp.ClientTimeout(total=10)
                    async with session.get(api_url, headers=request_headers, timeout=timeout) as response:
                        if response.status == 200:
                            data = await response.json()
                            
                            # 处理不同API的响应格式
                            if i == 0:  # TronGrid官方API
                                if data.get('data') and len(data['data']) > 0:
                                    account_data = data['data'][0]
                                    break
                            elif i == 1:  # TronScan API
                                if 'balance' in data:
                                    account_data = data
                                    break
                            elif i == 2:  # 备用TronGrid
                                if data.get('data') and len(data['data']) > 0:
                                    account_data = data['data'][0]
                                    break
                        else:
                            logger.warning(f"API端点 {i+1} 返回状态码: {response.status}")
                            
                except asyncio.TimeoutError:
                    logger.warning(f"API端点 {i+1} 请求超时")
                    continue
                except Exception as e:
                    logger.warning(f"API端点 {i+1} 请求失败: {e}")
                    continue
            
            if not account_data:
                logger.error(f"所有API端点都无法获取TRON地址 {address} 的数据")
                return {
                    "address": address,
                    "chain": "TRON",
                    "error": "查询失败，请检查地址格式或稍后重试",
                    "trx_balance": 0,
                    "tokens": {},
                    "timestamp": datetime.now().isoformat()
                }
            
            # 解析TRX余额
            trx_balance = 0
            if 'balance' in account_data:
                trx_balance = account_data['balance'] / 1000000  # 转换为TRX
            
            # 获取TRC20代币余额
            tokens = {}
            try:
                # 尝试获取代币余额
                token_endpoints = [
                    f"{self.tron_grid_url}/v1/accounts/{address}/tokens",
                    f"https://apilist.tronscanapi.com/api/account/tokens?address={address}"
                ]
                
                for j, token_url in enumerate(token_endpoints):
                    try:
                        request_headers = headers.copy()
                        if j > 0 and "TRON-PRO-API-KEY" in request_headers:
                            del request_headers["TRON-PRO-API-KEY"]
                        
                        timeout = aiohttp.ClientTimeout(total=8)
                        async with session.get(token_url, headers=request_headers, timeout=timeout) as token_response:
                            if token_response.status == 200:
                                token_data = await token_response.json()
                                
                                if j == 0:  # TronGrid格式
                                    for token in token_data.get('data', []):
                                        symbol = token.get('token_name', 'Unknown')
                                        balance = float(token.get('balance', 0)) / (10 ** token.get('token_decimal', 6))
                                        if balance > 0:
                                            tokens[symbol] = balance
                                elif j == 1:  # TronScan格式
                                    for token in token_data.get('data', []):
                                        symbol = token.get('tokenAbbr', 'Unknown')
                                        balance = float(token.get('balance', 0)) / (10 ** token.get('tokenDecimal', 6))
                                        if balance > 0:
                                            tokens[symbol] = balance
                                break
                                
                    except Exception as e:
                        logger.warning(f"代币API端点 {j+1} 失败: {e}")
                        continue
                        
            except Exception as e:
                logger.warning(f"获取代币余额失败: {e}")
            
            result = {
                "address": address,
                "chain": "TRON",
                "trx_balance": trx_balance,
                "tokens": tokens,
                "timestamp": datetime.now().isoformat()
            }
            
            logger.info(f"成功获取TRON地址 {address} 余额: TRX {trx_balance:.6f}, 代币 {len(tokens)} 种")
            return result
            
        except Exception as e:
            logger.error(f"获取TRON余额失败: {e}")
            return {
                "address": address,
                "chain": "TRON", 
                "error": f"查询异常: {str(e)}",
                "trx_balance": 0,
                "tokens": {},
                "timestamp": datetime.now().isoformat()
            }
    
    async def get_tron_transactions(self, address: str, limit: int = 10) -> List[Dict[str, Any]]:
        """获取TRON地址交易记录"""
        try:
            session = await self._get_session()
            
            # 尝试多个API端点
            api_endpoints = [
                {
                    'url': f"{self.tron_grid_url}/v1/accounts/{address}/transactions",
                    'params': {"limit": limit, "order_by": "block_timestamp,desc"},
                    'headers': {"TRON-PRO-API-KEY": Config.TRON_GRID_API_KEY} if Config.TRON_GRID_API_KEY else {}
                },
                {
                    'url': f"https://apilist.tronscan.org/api/transaction",
                    'params': {"sort": "-timestamp", "count": "true", "limit": limit, "start": 0, "address": address},
                    'headers': {}
                }
            ]
            
            for i, endpoint in enumerate(api_endpoints):
                try:
                    await asyncio.sleep(0.5)  # 避免频率限制
                    
                    async with session.get(
                        endpoint['url'], 
                        params=endpoint['params'], 
                        headers=endpoint['headers'],
                        timeout=aiohttp.ClientTimeout(total=8)
                    ) as response:
                        if response.status == 200:
                            data = await response.json()
                            transactions = []
                            
                            if i == 0:  # TronGrid格式
                                tx_list = data.get('data', [])
                                for tx in tx_list:
                                    tx_info = self._parse_trongrid_transaction(tx, address)
                                    if tx_info:
                                        transactions.append(tx_info)
                            else:  # TronScan格式
                                tx_list = data.get('data', [])
                                for tx in tx_list:
                                    tx_info = self._parse_tronscan_transaction(tx, address)
                                    if tx_info:
                                        transactions.append(tx_info)
                            
                            if transactions:
                                return transactions[:limit]
                            
                except Exception as e:
                    logger.warning(f"交易API端点 {i+1} 失败: {e}")
                    continue
            
            return []
            
        except Exception as e:
            logger.error(f"获取TRON交易记录失败: {e}")
            return []
    
    def _parse_trongrid_transaction(self, tx: dict, address: str) -> dict:
        """解析TronGrid交易格式"""
        try:
            tx_info = {
                "txid": tx.get('txID'),
                "block_timestamp": tx.get('block_timestamp'),
                "from_address": "",
                "to_address": "",
                "amount": 0,
                "token_symbol": "TRX",
                "type": "unknown"
            }
            
            # 解析合约调用
            for contract in tx.get('raw_data', {}).get('contract', []):
                contract_type = contract.get('type')
                value = contract.get('parameter', {}).get('value', {})
                
                if contract_type == 'TransferContract':
                    tx_info.update({
                        "from_address": value.get('owner_address', ''),
                        "to_address": value.get('to_address', ''),
                        "amount": value.get('amount', 0) / 1000000,
                        "token_symbol": "TRX",
                        "type": "transfer"
                    })
                elif contract_type == 'TriggerSmartContract':
                    # TRC20转账或其他智能合约调用
                    contract_address = value.get('contract_address', '')
                    
                    # 检查是否是USDT合约 (TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t)
                    if contract_address == 'TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t':
                        tx_info.update({
                            "token_symbol": "USDT",
                            "type": "trc20_transfer"
                        })
                    else:
                        tx_info.update({
                            "token_symbol": "TRC20",
                            "type": "trc20_transfer"
                        })
            
            return tx_info
            
        except Exception as e:
            logger.warning(f"解析TronGrid交易失败: {e}")
            return None
    
    def _parse_tronscan_transaction(self, tx: dict, address: str) -> dict:
        """解析TronScan交易格式"""
        try:
            tx_info = {
                "txid": tx.get('hash'),
                "block_timestamp": tx.get('timestamp'),
                "from_address": tx.get('ownerAddress', ''),
                "to_address": tx.get('toAddress', ''),
                "amount": tx.get('amount', 0) / 1000000,
                "token_symbol": tx.get('tokenName', 'TRX'),
                "type": tx.get('contractType', 'transfer').lower()
            }
            
            # 特殊处理USDT
            if tx.get('tokenName') == 'Tether USD':
                tx_info['token_symbol'] = 'USDT'
            
            return tx_info
            
        except Exception as e:
            logger.warning(f"解析TronScan交易失败: {e}")
            return None
    
    async def get_ethereum_balance(self, address: str) -> Optional[Dict[str, Any]]:
        """获取以太坊地址余额"""
        try:
            if not Config.ETHERSCAN_API_KEY:
                logger.warning("未配置Etherscan API Key")
                return None
            
            session = await self._get_session()
            
            # 获取ETH余额
            params = {
                "module": "account",
                "action": "balance",
                "address": address,
                "tag": "latest",
                "apikey": Config.ETHERSCAN_API_KEY
            }
            
            async with session.get(self.etherscan_url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    if data.get('status') == '1':
                        eth_balance = float(data['result']) / 1e18  # 转换为ETH
                        
                        return {
                            "address": address,
                            "chain": "ETHEREUM",
                            "eth_balance": eth_balance,
                            "tokens": {},  # 可以扩展获取ERC20代币
                            "timestamp": datetime.now().isoformat()
                        }
        except Exception as e:
            logger.error(f"获取以太坊余额失败: {e}")
        return None
    
    async def get_bsc_balance(self, address: str) -> Optional[Dict[str, Any]]:
        """获取BSC地址余额"""
        try:
            if not Config.BSC_SCAN_API_KEY:
                logger.warning("未配置BSCScan API Key")
                return None
            
            session = await self._get_session()
            
            # 获取BNB余额
            params = {
                "module": "account",
                "action": "balance",
                "address": address,
                "tag": "latest",
                "apikey": Config.BSC_SCAN_API_KEY
            }
            
            async with session.get(self.bscscan_url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    if data.get('status') == '1':
                        bnb_balance = float(data['result']) / 1e18  # 转换为BNB
                        
                        return {
                            "address": address,
                            "chain": "BSC",
                            "bnb_balance": bnb_balance,
                            "tokens": {},  # 可以扩展获取BEP20代币
                            "timestamp": datetime.now().isoformat()
                        }
        except Exception as e:
            logger.error(f"获取BSC余额失败: {e}")
        return None
    
    async def get_ton_balance(self, address: str) -> Optional[Dict[str, Any]]:
        """获取TON地址余额"""
        try:
            session = await self._get_session()
            
            # 获取TON余额 - 使用TON Center API
            url = f"{self.ton_center_url}/getAddressInformation"
            params = {"address": address}
            
            # 如果有API密钥，添加到参数中
            if Config.TON_API_KEY:
                params["api_key"] = Config.TON_API_KEY
            else:
                logger.warning("未配置TON API Key，使用限制访问（1请求/秒）")
            
            async with session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    
                    if not data.get('ok', False):
                        logger.error(f"TON API返回错误: {data.get('error', 'Unknown error')}")
                        return None
                    
                    result = data.get('result', {})
                    if not result:
                        logger.error("TON API返回空结果")
                        return None
                    
                    # 解析余额
                    balance_str = result.get('balance', '0')
                    ton_balance = int(balance_str) / 1e9 if balance_str.isdigit() else 0
                    
                    # 获取账户状态
                    account_state = result.get('state', 'unknown')
                    
                    # 目前TON Center API不直接支持Jetton查询，后续可以扩展
                    tokens = {}
                    
                    return {
                        "address": address,
                        "chain": "TON",
                        "ton_balance": ton_balance,
                        "account_state": account_state,
                        "tokens": tokens,
                        "timestamp": datetime.now().isoformat()
                    }
                else:
                    error_text = await response.text()
                    logger.error(f"TON API请求失败 ({response.status}): {error_text}")
                    
        except Exception as e:
            logger.error(f"获取TON余额失败: {e}")
        return None
    
    async def get_polygon_balance(self, address: str) -> Optional[Dict[str, Any]]:
        """获取Polygon地址余额"""
        try:
            session = await self._get_session()
            
            params = {
                'module': 'account',
                'action': 'balance',
                'address': address,
                'tag': 'latest'
            }
            
            if Config.POLYGON_API_KEY:
                params['apikey'] = Config.POLYGON_API_KEY
            
            async with session.get(self.polygonscan_url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    if data.get('status') == '1':
                        balance_wei = int(data.get('result', '0'))
                        balance_matic = balance_wei / 10**18
                        
                        return {
                            'chain': 'POLYGON',
                            'address': address,
                            'balance': balance_matic,
                            'symbol': 'MATIC',
                            'status': 'active',
                            'query_time': datetime.now().isoformat()
                        }
                        
        except Exception as e:
            logger.error(f"获取Polygon余额失败: {e}")
        return None
    
    async def get_arbitrum_balance(self, address: str) -> Optional[Dict[str, Any]]:
        """获取Arbitrum地址余额"""
        try:
            session = await self._get_session()
            
            params = {
                'module': 'account',
                'action': 'balance',
                'address': address,
                'tag': 'latest'
            }
            
            if Config.ARBITRUM_API_KEY:
                params['apikey'] = Config.ARBITRUM_API_KEY
            
            async with session.get(self.arbiscan_url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    if data.get('status') == '1':
                        balance_wei = int(data.get('result', '0'))
                        balance_eth = balance_wei / 10**18
                        
                        return {
                            'chain': 'ARBITRUM',
                            'address': address,
                            'balance': balance_eth,
                            'symbol': 'ETH',
                            'status': 'active',
                            'query_time': datetime.now().isoformat()
                        }
                        
        except Exception as e:
            logger.error(f"获取Arbitrum余额失败: {e}")
        return None
    
    async def get_optimism_balance(self, address: str) -> Optional[Dict[str, Any]]:
        """获取Optimism地址余额"""
        try:
            session = await self._get_session()
            
            params = {
                'module': 'account',
                'action': 'balance',
                'address': address,
                'tag': 'latest'
            }
            
            if Config.OPTIMISM_API_KEY:
                params['apikey'] = Config.OPTIMISM_API_KEY
            
            async with session.get(self.optimism_url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    if data.get('status') == '1':
                        balance_wei = int(data.get('result', '0'))
                        balance_eth = balance_wei / 10**18
                        
                        return {
                            'chain': 'OPTIMISM',
                            'address': address,
                            'balance': balance_eth,
                            'symbol': 'ETH',
                            'status': 'active',
                            'query_time': datetime.now().isoformat()
                        }
                        
        except Exception as e:
            logger.error(f"获取Optimism余额失败: {e}")
        return None
    
    async def get_avalanche_balance(self, address: str) -> Optional[Dict[str, Any]]:
        """获取Avalanche地址余额"""
        try:
            session = await self._get_session()
            
            params = {
                'module': 'account',
                'action': 'balance',
                'address': address,
                'tag': 'latest'
            }
            
            if Config.AVALANCHE_API_KEY:
                params['apikey'] = Config.AVALANCHE_API_KEY
            
            async with session.get(self.snowtrace_url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    if data.get('status') == '1':
                        balance_wei = int(data.get('result', '0'))
                        balance_avax = balance_wei / 10**18
                        
                        return {
                            'chain': 'AVALANCHE',
                            'address': address,
                            'balance': balance_avax,
                            'symbol': 'AVAX',
                            'status': 'active',
                            'query_time': datetime.now().isoformat()
                        }
                        
        except Exception as e:
            logger.error(f"获取Avalanche余额失败: {e}")
        return None
    
    async def get_fantom_balance(self, address: str) -> Optional[Dict[str, Any]]:
        """获取Fantom地址余额"""
        try:
            session = await self._get_session()
            
            params = {
                'module': 'account',
                'action': 'balance',
                'address': address,
                'tag': 'latest'
            }
            
            if Config.FANTOM_API_KEY:
                params['apikey'] = Config.FANTOM_API_KEY
            
            async with session.get(self.ftmscan_url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    if data.get('status') == '1':
                        balance_wei = int(data.get('result', '0'))
                        balance_ftm = balance_wei / 10**18
                        
                        return {
                            'chain': 'FANTOM',
                            'address': address,
                            'balance': balance_ftm,
                            'symbol': 'FTM',
                            'status': 'active',
                            'query_time': datetime.now().isoformat()
                        }
                        
        except Exception as e:
            logger.error(f"获取Fantom余额失败: {e}")
        return None
    
    async def get_solana_balance(self, address: str) -> Optional[Dict[str, Any]]:
        """获取Solana地址余额"""
        try:
            session = await self._get_session()
            
            payload = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "getBalance",
                "params": [address]
            }
            
            headers = {'Content-Type': 'application/json'}
            if Config.SOLANA_API_KEY:
                headers['Authorization'] = f'Bearer {Config.SOLANA_API_KEY}'
            
            async with session.post(self.solana_url, json=payload, headers=headers) as response:
                if response.status == 200:
                    data = await response.json()
                    if 'result' in data:
                        balance_lamports = data['result']['value']
                        balance_sol = balance_lamports / 10**9  # 1 SOL = 10^9 lamports
                        
                        return {
                            'chain': 'SOLANA',
                            'address': address,
                            'balance': balance_sol,
                            'symbol': 'SOL',
                            'status': 'active',
                            'query_time': datetime.now().isoformat()
                        }
                        
        except Exception as e:
            logger.error(f"获取Solana余额失败: {e}")
        return None
    
    async def query_address(self, address: str, chain_type: str = "TRON") -> Optional[Dict[str, Any]]:
        """查询地址信息"""
        chain_type = chain_type.upper()
        
        if chain_type == "TRON":
            return await self.get_tron_balance(address)
        elif chain_type == "ETHEREUM":
            return await self.get_ethereum_balance(address)
        elif chain_type == "BSC":
            return await self.get_bsc_balance(address)
        elif chain_type == "POLYGON":
            return await self.get_polygon_balance(address)
        elif chain_type == "ARBITRUM":
            return await self.get_arbitrum_balance(address)
        elif chain_type == "OPTIMISM":
            return await self.get_optimism_balance(address)
        elif chain_type == "AVALANCHE":
            return await self.get_avalanche_balance(address)
        elif chain_type == "FANTOM":
            return await self.get_fantom_balance(address)
        elif chain_type == "SOLANA":
            return await self.get_solana_balance(address)
        elif chain_type == "TON":
            return await self.get_ton_balance(address)
        else:
            logger.error(f"不支持的链类型: {chain_type}")
            return None
    
    def validate_address(self, address: str, chain_type: str = "TRON") -> bool:
        """验证地址格式"""
        chain_type = chain_type.upper()
        
        if chain_type == "TRON":
            # TRON地址以T开头，长度34
            return address.startswith('T') and len(address) == 34
        elif chain_type in ["ETHEREUM", "BSC", "POLYGON", "ARBITRUM", "OPTIMISM", "AVALANCHE", "FANTOM"]:
            # EVM兼容链地址以0x开头，长度42
            return address.startswith('0x') and len(address) == 42
        elif chain_type == "SOLANA":
            # Solana地址通常32-44字符，Base58编码
            import re
            if len(address) >= 32 and len(address) <= 44:
                # 检查是否为Base58字符
                base58_pattern = r'^[1-9A-HJ-NP-Za-km-z]+$'
                return bool(re.match(base58_pattern, address))
            return False
        elif chain_type == "TON":
            # TON地址格式验证 (支持多种格式)
            # User-friendly格式: EQxxxxxx 或 UQxxxxxx (48字符)
            if address.startswith(('EQ', 'UQ')) and len(address) == 48:
                return True
            # Raw格式: 64字符十六进制
            if len(address) == 64 and all(c in '0123456789ABCDEFabcdef' for c in address):
                return True
            # 其他可能的格式
            return False
        
        return False

# 全局实例
exchange_rate_api = ExchangeRateAPI()
blockchain_api = BlockchainAPI()

async def cleanup_apis():
    """清理API客户端"""
    await exchange_rate_api.close()
    await blockchain_api.close() 