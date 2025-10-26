# market_analyzer.py - УМНЫЙ АНАЛИЗАТОР РЫНКА
"""
Определяет текущий режим рынка и адаптирует стратегию под него.
"""
import numpy as np
import pandas as pd
import pandas_ta as ta
import logging

logger = logging.getLogger(__name__)

class MarketAnalyzer:
    """
    Анализирует текущий режим рынка:
    - TREND (тренд)
    - FLAT (флэт/консолидация)
    - HIGH_VOLATILITY (высокая волатильность)
    - LOW_VOLATILITY (низкая волатильность)
    """
    
    def __init__(self, atr_period: int = 14, adx_period: int = 14):
        self.atr_period = atr_period
        self.adx_period = adx_period
        self.logger = logging.getLogger(__name__)
    
    def detect_regime(self, df: pd.DataFrame) -> dict:
        """
        Определяет текущий режим рынка.
        
        Returns:
            dict: {
                'regime': 'TREND' | 'FLAT' | 'HIGH_VOL' | 'LOW_VOL',
                'trend_direction': 'UP' | 'DOWN' | 'NONE',
                'atr_percent': float,
                'adx_value': float,
                'confidence': float (0-100)
            }
        """
        try:
            close = df['Close']
            high = df['High']
            low = df['Low']
            
            # === 1. ATR для волатильности ===
            atr = ta.atr(high, low, close, length=self.atr_period)
            atr_percent = (atr / close * 100).iloc[-1]
            
            # === 2. ADX для силы тренда ===
            adx_df = ta.adx(high, low, close, length=self.adx_period)
            adx_value = adx_df['ADX_14'].iloc[-1] if 'ADX_14' in adx_df.columns else 25
            
            # === 3. Linear Regression для направления ===
            period = 20
            x = np.arange(period)
            y = close.iloc[-period:].values
            
            if len(y) == period:
                slope, intercept = np.polyfit(x, y, 1)
                slope_percent = (slope / y[-1]) * 100
            else:
                slope_percent = 0
            
            # === 4. Определение режима ===
            regime = 'FLAT'
            trend_direction = 'NONE'
            confidence = 50
            
            # Тренд: ADX > 25 и сильный наклон
            if adx_value > 25 and abs(slope_percent) > 0.5:
                regime = 'TREND'
                trend_direction = 'UP' if slope_percent > 0 else 'DOWN'
                confidence = min(100, adx_value + abs(slope_percent) * 10)
            
            # Высокая волатильность
            elif atr_percent > 3.0:
                regime = 'HIGH_VOL'
                confidence = min(100, atr_percent * 20)
            
            # Низкая волатильность
            elif atr_percent < 1.0:
                regime = 'LOW_VOL'
                confidence = max(30, 100 - (atr_percent * 50))
            
            # Флэт: ADX < 20 и слабый наклон
            else:
                regime = 'FLAT'
                confidence = max(30, 100 - adx_value * 2)
            
            result = {
                'regime': regime,
                'trend_direction': trend_direction,
                'atr_percent': round(atr_percent, 2),
                'adx_value': round(adx_value, 1),
                'slope_percent': round(slope_percent, 3),
                'confidence': round(confidence, 1)
            }
            
            self.logger.debug(f"Market regime: {result}")
            return result
            
        except Exception as e:
            self.logger.error(f"Error detecting market regime: {e}")
            return {
                'regime': 'UNKNOWN',
                'trend_direction': 'NONE',
                'atr_percent': 0,
                'adx_value': 0,
                'confidence': 0
            }
    
    def get_regime_strategy_params(self, regime: str) -> dict:
        """
        Возвращает оптимальные параметры стратегии для текущего режима.
        
        Args:
            regime: Режим рынка ('TREND', 'FLAT', 'HIGH_VOL', 'LOW_VOL')
        
        Returns:
            dict: Параметры стратегии
        """
        params = {
            'TREND': {
                'atr_multiplier_sl': 2.0,  # Более широкий SL для трендов
                'tp1_rr': 2.0,
                'tp2_rr': 3.5,
                'tp3_rr': 5.0,
                'position_size_mult': 1.2,  # Увеличиваем позицию в тренде
                'entry_threshold': 2.0,  # Более агрессивные входы
            },
            'FLAT': {
                'atr_multiplier_sl': 1.5,  # Более плотный SL во флэте
                'tp1_rr': 1.5,
                'tp2_rr': 2.5,
                'tp3_rr': 4.0,
                'position_size_mult': 0.8,  # Уменьшаем позицию во флэте
                'entry_threshold': 2.5,  # Более осторожные входы
            },
            'HIGH_VOL': {
                'atr_multiplier_sl': 2.5,  # Очень широкий SL при высокой волатильности
                'tp1_rr': 1.8,
                'tp2_rr': 3.0,
                'tp3_rr': 5.5,
                'position_size_mult': 0.7,  # Уменьшаем риск
                'entry_threshold': 3.0,  # Очень осторожные входы
            },
            'LOW_VOL': {
                'atr_multiplier_sl': 1.2,  # Очень плотный SL при низкой волатильности
                'tp1_rr': 1.3,
                'tp2_rr': 2.0,
                'tp3_rr': 3.0,
                'position_size_mult': 1.0,  # Нормальный размер позиции
                'entry_threshold': 1.5,  # Более агрессивные входы
            }
        }
        
        return params.get(regime, params['FLAT'])

