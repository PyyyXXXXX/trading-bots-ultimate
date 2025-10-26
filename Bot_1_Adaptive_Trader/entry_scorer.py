# entry_scorer.py - ОЦЕНКА КАЧЕСТВА ВХОДА
"""
Оценивает качество потенциального входа по шкале 0-100.
Входит в сделку ТОЛЬКО если Score > 70.
"""
import pandas as pd
import pandas_ta as ta
import numpy as np
import logging

logger = logging.getLogger(__name__)

class EntryScorer:
    """
    Оценивает качество входа на основе 6 факторов:
    1. Trend Strength (20 points)
    2. Volume Confirmation (15 points)
    3. Support/Resistance (15 points)
    4. Multiple Timeframe Alignment (20 points)
    5. Historical Win Rate (15 points)
    6. Current Market Regime (15 points)
    """
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.min_score = 70  # Минимальный балл для входа
    
    def calculate_score(self, df: pd.DataFrame, is_long: bool, 
                       market_regime: dict, win_rate_history: float = 0.5) -> dict:
        """
        Рассчитывает Score для потенциального входа.
        
        Args:
            df: DataFrame с OHLCV данными
            is_long: True для Long, False для Short
            market_regime: Результат из MarketAnalyzer
            win_rate_history: Исторический Win Rate для этой монеты (0-1)
        
        Returns:
            dict: {
                'total_score': int (0-100),
                'breakdown': dict,
                'should_enter': bool
            }
        """
        try:
            breakdown = {}
            
            # === 1. TREND STRENGTH (20 points) ===
            trend_score = self._score_trend_strength(df, is_long)
            breakdown['trend_strength'] = trend_score
            
            # === 2. VOLUME CONFIRMATION (15 points) ===
            volume_score = self._score_volume(df)
            breakdown['volume_confirmation'] = volume_score
            
            # === 3. SUPPORT/RESISTANCE (15 points) ===
            sr_score = self._score_support_resistance(df, is_long)
            breakdown['support_resistance'] = sr_score
            
            # === 4. MULTIPLE TIMEFRAME ALIGNMENT (20 points) ===
            mtf_score = self._score_mtf_alignment(df, is_long)
            breakdown['mtf_alignment'] = mtf_score
            
            # === 5. HISTORICAL WIN RATE (15 points) ===
            history_score = win_rate_history * 15
            breakdown['historical_win_rate'] = round(history_score, 1)
            
            # === 6. MARKET REGIME (15 points) ===
            regime_score = self._score_market_regime(market_regime, is_long)
            breakdown['market_regime'] = regime_score
            
            # === TOTAL ===
            total_score = sum(breakdown.values())
            should_enter = total_score >= self.min_score
            
            result = {
                'total_score': round(total_score, 1),
                'breakdown': breakdown,
                'should_enter': should_enter
            }
            
            self.logger.debug(f"Entry score: {result}")
            return result
            
        except Exception as e:
            self.logger.error(f"Error calculating entry score: {e}")
            return {
                'total_score': 0,
                'breakdown': {},
                'should_enter': False
            }
    
    def _score_trend_strength(self, df: pd.DataFrame, is_long: bool) -> float:
        """
        Оценка силы тренда (0-20 points).
        """
        try:
            close = df['Close']
            
            # EMA 20 и 50
            ema_20 = ta.ema(close, length=20)
            ema_50 = ta.ema(close, length=50)
            
            if ema_20 is None or ema_50 is None:
                return 0
            
            current_price = close.iloc[-1]
            ema_20_val = ema_20.iloc[-1]
            ema_50_val = ema_50.iloc[-1]
            
            if is_long:
                # Long: цена > EMA20 > EMA50
                if current_price > ema_20_val > ema_50_val:
                    # Расстояние от EMA определяет силу
                    distance = (current_price - ema_50_val) / ema_50_val * 100
                    score = min(20, 10 + distance * 50)
                    return max(0, score)
                elif current_price > ema_20_val:
                    return 10
                else:
                    return 5
            else:
                # Short: цена < EMA20 < EMA50
                if current_price < ema_20_val < ema_50_val:
                    distance = (ema_50_val - current_price) / ema_50_val * 100
                    score = min(20, 10 + distance * 50)
                    return max(0, score)
                elif current_price < ema_20_val:
                    return 10
                else:
                    return 5
        except:
            return 0
    
    def _score_volume(self, df: pd.DataFrame) -> float:
        """
        Оценка подтверждения объемом (0-15 points).
        """
        try:
            volume = df['Volume']
            volume_ema = ta.ema(volume, length=20)
            
            if volume_ema is None:
                return 0
            
            current_volume = volume.iloc[-1]
            avg_volume = volume_ema.iloc[-1]
            
            if current_volume > avg_volume * 2.0:
                return 15  # Очень сильный объем
            elif current_volume > avg_volume * 1.5:
                return 12  # Сильный объем
            elif current_volume > avg_volume * 1.2:
                return 9   # Хороший объем
            elif current_volume > avg_volume:
                return 6   # Нормальный объем
            else:
                return 3   # Слабый объем
        except:
            return 0
    
    def _score_support_resistance(self, df: pd.DataFrame, is_long: bool) -> float:
        """
        Оценка близости к S/R (0-15 points).
        """
        try:
            close = df['Close']
            high = df['High']
            low = df['Low']
            
            # Находим локальные макс/мин за последние 50 баров
            period = min(50, len(df))
            local_highs = high.iloc[-period:].nlargest(5).mean()
            local_lows = low.iloc[-period:].nsmallest(5).mean()
            
            current_price = close.iloc[-1]
            
            if is_long:
                # Long: лучше когда цена возле support
                distance_to_support = (current_price - local_lows) / local_lows * 100
                if distance_to_support < 1:  # Очень близко к support
                    return 15
                elif distance_to_support < 2:
                    return 12
                elif distance_to_support < 5:
                    return 9
                else:
                    return 6
            else:
                # Short: лучше когда цена возле resistance
                distance_to_resistance = (local_highs - current_price) / current_price * 100
                if distance_to_resistance < 1:
                    return 15
                elif distance_to_resistance < 2:
                    return 12
                elif distance_to_resistance < 5:
                    return 9
                else:
                    return 6
        except:
            return 0
    
    def _score_mtf_alignment(self, df: pd.DataFrame, is_long: bool) -> float:
        """
        Оценка согласованности на разных таймфреймах (0-20 points).
        
        Для полной реализации требуется загрузка данных с других таймфреймов.
        Здесь - упрощенная версия на основе разных периодов.
        """
        try:
            close = df['Close']
            
            # Эмулируем "разные таймфреймы" через разные EMA периоды
            ema_short = ta.ema(close, length=10)   # "Короткий TF"
            ema_medium = ta.ema(close, length=50)  # "Средний TF"
            ema_long = ta.ema(close, length=200)   # "Длинный TF"
            
            if ema_short is None or ema_medium is None or ema_long is None:
                return 10  # Нейтральный балл
            
            short_val = ema_short.iloc[-1]
            medium_val = ema_medium.iloc[-1]
            long_val = ema_long.iloc[-1]
            
            if is_long:
                # Long: short > medium > long
                if short_val > medium_val > long_val:
                    return 20  # Полное согласование
                elif short_val > medium_val:
                    return 15  # Частичное согласование
                elif short_val > long_val:
                    return 10
                else:
                    return 5
            else:
                # Short: short < medium < long
                if short_val < medium_val < long_val:
                    return 20
                elif short_val < medium_val:
                    return 15
                elif short_val < long_val:
                    return 10
                else:
                    return 5
        except:
            return 10  # Нейтральный балл при ошибке
    
    def _score_market_regime(self, market_regime: dict, is_long: bool) -> float:
        """
        Оценка соответствия текущему режиму рынка (0-15 points).
        """
        try:
            regime = market_regime.get('regime', 'UNKNOWN')
            trend_dir = market_regime.get('trend_direction', 'NONE')
            confidence = market_regime.get('confidence', 50)
            
            base_score = (confidence / 100) * 15
            
            # Бонус за согласованность
            if regime == 'TREND':
                if (is_long and trend_dir == 'UP') or (not is_long and trend_dir == 'DOWN'):
                    return min(15, base_score * 1.2)  # +20% бонус
            elif regime == 'HIGH_VOL':
                return base_score * 0.8  # -20% за высокую волатильность
            elif regime == 'LOW_VOL':
                return base_score * 0.9  # -10% за низкую волатильность
            
            return base_score
        except:
            return 7.5  # Средний балл при ошибке

