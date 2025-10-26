# data_loader.py (IMPROVED v2.0)
import logging
import ccxt
import pandas as pd
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

# Минимальное количество свечей для разных таймфреймов (улучшено)
MIN_CANDLES_REQUIRED = {
    '3m': 300,   # Увеличено для лучшей точности
    '5m': 400,   # Увеличено
    '15m': 300,  # Увеличено
    '30m': 200,  # Увеличено
    '1h': 150,   # Увеличено
    '4h': 100,   # Увеличено
}

def check_coin_age(symbol: str, min_days: int = 1) -> tuple[bool, int]:
    """
    Проверяет возраст монеты (сколько дней истории доступно).
    
    Args:
        symbol: Торговая пара (BTCUSDT или BTC/USDT)
        min_days: Минимальное количество дней истории
    
    Returns:
        (bool, int): (Подходит ли монета, количество доступных дней)
    """
    try:
        exchange = ccxt.binance()
        normalized_symbol = normalize_symbol(symbol)
        ohlcv = exchange.fetch_ohlcv(normalized_symbol, '1d', limit=1000)
        
        if not ohlcv or len(ohlcv) < min_days:
            logger.warning(f"[X] {symbol}: Insufficient history ({len(ohlcv) if ohlcv else 0} days < {min_days})")
            return False, len(ohlcv) if ohlcv else 0
        
        logger.info(f"[OK] {symbol}: History {len(ohlcv)} days (>= {min_days})")
        return True, len(ohlcv)
        
    except Exception as e:
        logger.error(f"Error checking age for {symbol}: {e}")
        return False, 0

def get_suitable_timeframes(days_available: int) -> list[str]:
    """
    Определяет подходящие таймфреймы в зависимости от возраста монеты.
    """
    suitable = []
    
    if days_available >= 1:
        suitable.append('3m')
        suitable.append('5m')
    if days_available >= 2:
        suitable.append('15m')
    if days_available >= 3:
        suitable.append('30m')
    if days_available >= 4:
        suitable.append('1h')
    if days_available >= 8:
        suitable.append('4h')
    
    logger.info(f"For {days_available} days: {', '.join(suitable)}")
    return suitable

def validate_data_for_strategy(df: pd.DataFrame, timeframe: str) -> tuple[bool, str]:
    """
    Валидация данных перед запуском стратегии.
    """
    if df is None or df.empty:
        return False, "Data is empty"
    
    min_required = MIN_CANDLES_REQUIRED.get(timeframe, 300)
    if len(df) < min_required:
        return False, f"Insufficient data: {len(df)} < {min_required} candles"
    
    required_columns = ['Open', 'High', 'Low', 'Close', 'Volume']
    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        return False, f"Missing columns: {', '.join(missing_columns)}"
    
    nan_counts = df[required_columns].isna().sum()
    if nan_counts.any():
        return False, f"Found NaN values: {nan_counts[nan_counts > 0].to_dict()}"
    
    price_columns = ['Open', 'High', 'Low', 'Close']
    for col in price_columns:
        if (df[col] <= 0).any():
            return False, f"Found zero/negative prices in {col}"
    
    if (df['High'] < df['Low']).any():
        return False, "High < Low"
    if (df['High'] < df['Close']).any() or (df['High'] < df['Open']).any():
        return False, "High < Close/Open"
    if (df['Low'] > df['Close']).any() or (df['Low'] > df['Open']).any():
        return False, "Low > Close/Open"
    
    return True, "Data is valid"

def normalize_symbol(symbol: str) -> str:
    """
    Нормализует символ торговой пары к формату BTC/USDT (SPOT).
    """
    if ':USDT' in symbol:
        symbol = symbol.replace(':USDT', '')
    if '/' in symbol:
        return symbol
    if symbol.endswith('USDT'):
        base = symbol[:-4]
        return f"{base}/USDT"
    return symbol

def fetch_data(symbol: str, timeframe: str, limit: int = 1000) -> pd.DataFrame:
    """
    Загружает OHLCV данные с Binance с улучшенной обработкой ошибок.
    """
    try:
        exchange = ccxt.binance()
        normalized_symbol = normalize_symbol(symbol)
        logger.info(f"Requesting {limit} candles for {normalized_symbol} on {timeframe}")
        
        ohlcv = exchange.fetch_ohlcv(normalized_symbol, timeframe, limit=limit)
        
        if not ohlcv:
            logger.warning(f"Empty data for {symbol} on {timeframe}")
            return None
            
        df = pd.DataFrame(ohlcv, columns=['timestamp', 'Open', 'High', 'Low', 'Close', 'Volume'])
        df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
        df.set_index('timestamp', inplace=True)
        
        is_valid, error_msg = validate_data_for_strategy(df, timeframe)
        if not is_valid:
            logger.warning(f"[X] Invalid data for {symbol} on {timeframe}: {error_msg}")
            return None
        
        logger.info(f"[OK] Successfully loaded {len(df)} candles for {symbol} on {timeframe}")
        return df
        
    except ccxt.NetworkError as e:
        logger.error(f"Network error for {symbol}: {e}")
        return None
    except ccxt.ExchangeError as e:
        logger.error(f"Exchange error for {symbol}: {e}")
        return None
    except Exception as e:
        logger.error(f"Unknown error for {symbol}: {e}", exc_info=True)
        return None

def fetch_daily_data_for_volatility(symbol: str, days_needed: int) -> pd.DataFrame:
    """
    Загружает дневные данные для расчета волатильности.
    """
    try:
        exchange = ccxt.binance()
        normalized_symbol = normalize_symbol(symbol)
        limit = days_needed + 5
        
        logger.debug(f"Requesting {limit} daily candles for {normalized_symbol}")
        ohlcv = exchange.fetch_ohlcv(normalized_symbol, '1d', limit=limit)
        
        if not ohlcv:
            logger.warning(f"Empty daily data for {normalized_symbol}")
            return None
            
        df = pd.DataFrame(ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
        
        if df.empty:
            logger.warning(f"Empty daily DataFrame for {symbol}")
            return None
            
        df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms').dt.date
        df['dailyVolatility'] = ((df['high'] - df['low']) / df['low'].replace(0, pd.NA) * 100).fillna(0)
        
        logger.debug(f"Successfully calculated volatility for {symbol}")
        return df[['timestamp', 'dailyVolatility']]
        
    except ccxt.NetworkError as e:
        logger.error(f"Network error for daily data {symbol}: {e}")
        return None
    except ccxt.ExchangeError as e:
        logger.error(f"Exchange error for daily data {symbol}: {e}")
        return None
    except Exception as e:
        logger.error(f"Error fetching daily data for {symbol}: {e}", exc_info=True)
        return None

