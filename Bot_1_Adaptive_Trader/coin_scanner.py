# coin_scanner.py (COPIED AND IMPROVED)
import ccxt
import logging
from datetime import datetime, timedelta
import pandas as pd
import numpy as np
from typing import List, Dict, Optional

logger = logging.getLogger(__name__)

class CoinScanner:
    """Класс для сканирования и анализа торговых пар."""
    
    def __init__(self):
        try:
            self.exchange = ccxt.binance({
                'apiKey': '',
                'secret': '',
                'sandbox': False,
                'rateLimit': 1200,
                'enableRateLimit': True,
            })
            self.logger = logging.getLogger(__name__)
            self.logger.info("CoinScanner initialized successfully")
        except Exception as e:
            self.logger.error(f"CoinScanner initialization error: {e}")
            raise

    def get_all_symbols(self, market_type: str = 'spot') -> List[str]:
        """Получение всех доступных торговых пар."""
        try:
            markets = self.exchange.load_markets()
            
            if market_type == 'spot':
                symbols = [
                    symbol.replace('/', '') for symbol, market in markets.items()
                    if market['quote'] == 'USDT' and market['active'] and market.get('type') == 'spot' and ':' not in symbol
                ]
            else:  # futures
                symbols = [
                    symbol.replace('/', '').replace(':USDT', '') for symbol, market in markets.items()
                    if market['quote'] == 'USDT' and market['active'] and (market.get('type') in ['future', 'swap'] or ':' in symbol)
                ]
            
            self.logger.info(f"Retrieved {len(symbols)} {market_type.upper()} USDT pairs")
            return sorted(symbols)
        except Exception as e:
            self.logger.error(f"Error fetching symbols: {e}")
            return []

    def scan_coins(self, scan_type: str = 'high_activity', market_type: str = 'spot', limit: int = 50) -> List[Dict]:
        """Сканирование монет по заданному типу."""
        try:
            if scan_type == 'new_listings' or scan_type == 'high_activity':
                return self._scan_high_activity(market_type, limit)
            elif scan_type == 'high_volatility':
                return self._scan_high_volatility(market_type, limit)
            elif scan_type == 'volume_spikes':
                return self._scan_volume_spikes(market_type, limit)
            elif scan_type == 'all':
                return self._scan_all(market_type, limit)
            else:
                return []
        except Exception as e:
            self.logger.error(f"Scan error: {e}")
            return []

    def _scan_high_activity(self, market_type: str, limit: int) -> List[Dict]:
        """Поиск активных монет (высокая волатильность или объем)."""
        try:
            all_symbols = self.get_all_symbols(market_type)
            active_coins = []
            
            for symbol in all_symbols:
                try:
                    ccxt_symbol = self._to_ccxt_format(symbol)
                    ticker = self.exchange.fetch_ticker(ccxt_symbol)
                    
                    volatility = ticker.get('percentage')
                    if volatility is None:
                        continue
                    
                    volume = ticker.get('quoteVolume', 0)
                    if volume is None:
                        volume = 0
                    
                    # Высокая активность: волатильность > 3% или объем > 300K
                    if abs(volatility) > 3.0 or volume > 300000:
                        active_coins.append({
                            'symbol': symbol,
                            'price': ticker['last'],
                            'change_24h': volatility,
                            'volume': volume,
                            'volatility': abs(volatility)
                        })
                    
                    if len(active_coins) >= limit:
                        break
                        
                except Exception as e:
                    self.logger.debug(f"Skipped {symbol}: {e}")
                    continue
            
            active_coins.sort(key=lambda x: x['volatility'] + (x['volume'] / 100000), reverse=True)
            return active_coins[:limit]
            
        except Exception as e:
            self.logger.error(f"High activity scan error: {e}")
            return []

    def _scan_high_volatility(self, market_type: str, limit: int) -> List[Dict]:
        """Поиск высоковолатильных монет."""
        try:
            all_symbols = self.get_all_symbols(market_type)
            volatile_coins = []
            
            for symbol in all_symbols:
                try:
                    ccxt_symbol = self._to_ccxt_format(symbol)
                    ticker = self.exchange.fetch_ticker(ccxt_symbol)
                    
                    volatility = ticker.get('percentage')
                    if volatility is None:
                        continue
                    
                    if abs(volatility) > 5.0:
                        volatile_coins.append({
                            'symbol': symbol,
                            'price': ticker['last'],
                            'change_24h': volatility,
                            'volume': ticker.get('quoteVolume', 0) or 0,
                            'volatility': abs(volatility)
                        })
                    
                    if len(volatile_coins) >= limit:
                        break
                        
                except Exception as e:
                    self.logger.debug(f"Skipped {symbol}: {e}")
                    continue
            
            volatile_coins.sort(key=lambda x: x['volatility'], reverse=True)
            return volatile_coins[:limit]
            
        except Exception as e:
            self.logger.error(f"High volatility scan error: {e}")
            return []

    def _scan_volume_spikes(self, market_type: str, limit: int) -> List[Dict]:
        """Поиск монет со спайками объема."""
        try:
            all_symbols = self.get_all_symbols(market_type)
            volume_spikes = []
            
            for symbol in all_symbols:
                try:
                    ccxt_symbol = self._to_ccxt_format(symbol)
                    ticker = self.exchange.fetch_ticker(ccxt_symbol)
                    
                    volume = ticker.get('quoteVolume', 0)
                    if volume is None:
                        volume = 0
                    
                    if volume > 500000:
                        volume_spikes.append({
                            'symbol': symbol,
                            'price': ticker['last'],
                            'change_24h': ticker.get('percentage', 0) or 0,
                            'volume': volume,
                            'volatility': abs(ticker.get('percentage', 0) or 0)
                        })
                    
                    if len(volume_spikes) >= limit:
                        break
                        
                except Exception as e:
                    self.logger.debug(f"Skipped {symbol}: {e}")
                    continue
            
            volume_spikes.sort(key=lambda x: x['volume'], reverse=True)
            return volume_spikes[:limit]
            
        except Exception as e:
            self.logger.error(f"Volume spikes scan error: {e}")
            return []

    def _scan_all(self, market_type: str, limit: int) -> List[Dict]:
        """Комбинированное сканирование всех типов."""
        try:
            active = self._scan_high_activity(market_type, limit // 3)
            volatile = self._scan_high_volatility(market_type, limit // 3)
            volume = self._scan_volume_spikes(market_type, limit // 3)
            
            all_coins = active + volatile + volume
            
            # Удаляем дубликаты
            seen = set()
            unique_coins = []
            for coin in all_coins:
                if coin['symbol'] not in seen:
                    seen.add(coin['symbol'])
                    unique_coins.append(coin)
            
            unique_coins.sort(key=lambda x: x['volatility'] + (x['volume'] / 100000), reverse=True)
            return unique_coins[:limit]
            
        except Exception as e:
            self.logger.error(f"Combined scan error: {e}")
            return []

    def _to_ccxt_format(self, symbol: str) -> str:
        """Конвертирует BTCUSDT в BTC/USDT для CCXT."""
        if '/' in symbol:
            return symbol
        if ':USDT' in symbol:
            symbol = symbol.replace(':USDT', '')
        if symbol.endswith('USDT'):
            base = symbol[:-4]
            return f"{base}/USDT"
        return symbol

