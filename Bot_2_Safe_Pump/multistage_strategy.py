# multistage_strategy.py - СТРАТЕГИЯ С ЭТАПНЫМ РОСТОМ
"""
Торговая стратегия для безопасного разгона депозита через 4 этапа.
"""
import logging
import pandas as pd
import pandas_ta as ta
import numpy as np
from backtesting import Strategy
from stage_manager import StageManager

logger = logging.getLogger(__name__)

def custom_price_impulse(series, n):
    """Расчет импульса цены."""
    price_lookback_ago = pd.Series(series).shift(n)
    impulse = (pd.Series(series) - price_lookback_ago).abs()
    return (impulse / price_lookback_ago.replace(0, np.nan) * 100).fillna(0)

class MultiStageStrategy(Strategy):
    """
    💰 MULTI-STAGE GROWTH STRATEGY
    
    Особенности:
    1. Динамический leverage (5x → 12x)
    2. Адаптивный риск (5% → 8%)
    3. Автоматическая фиксация прибыли (50%)
    4. Откат при просадке
    5. Защита от ликвидации
    """
    
    # === БАЗОВЫЕ ПАРАМЕТРЫ ===
    initial_capital = 100.0
    volatilityThreshold = 3.0
    minVolume = 200000.0
    volumeSpikeMultiplier = 3.5
    priceMoveThreshold = 1.8
    lookbackMinutes = 8
    impulsePeriod = 12
    atrPeriod = 42
    
    # === ПАРАМЕТРЫ TP/SL ===
    atrMultiplierSL = 1.8
    tp1RR = 2.0
    tp2RR = 3.5
    tp3RR = 5.5
    trailingActivationRR = 0.8
    trailingStopAtrMult = 1.2
    maxTradeHours = 24

    def init(self):
        # === STAGE MANAGER ===
        self.stage_manager = StageManager(initial_capital=self.initial_capital)
        
        # === ОСНОВНЫЕ ИНДИКАТОРЫ ===
        self.volume_ema = self.I(ta.ema, pd.Series(self.data.Volume), length=20)
        self.atr = self.I(ta.atr, pd.Series(self.data.High), pd.Series(self.data.Low), 
                         pd.Series(self.data.Close), length=self.atrPeriod)
        self.local_high = self.I(lambda x, n: pd.Series(x).rolling(n, min_periods=1).max(), 
                                self.data.High, self.lookbackMinutes)
        self.local_low = self.I(lambda x, n: pd.Series(x).rolling(n, min_periods=1).min(), 
                               self.data.Low, self.lookbackMinutes)
        self.price_impulse = self.I(custom_price_impulse, self.data.Close, self.impulsePeriod)
        
        # === ДОПОЛНИТЕЛЬНЫЕ ИНДИКАТОРЫ ===
        self.rsi = self.I(ta.rsi, pd.Series(self.data.Close), length=14)
        self.bb_upper, self.bb_middle, self.bb_lower = self.I(ta.bbands, 
                                                             pd.Series(self.data.Close), 
                                                             length=20, std=2)
        self.macd, self.macd_signal, self.macd_hist = self.I(ta.macd, 
                                                            pd.Series(self.data.Close))
        
        # === СОСТОЯНИЕ ===
        self.trailing_active = False
        self.trading_stopped = False  # Флаг остановки торговли
        
        logger.info("MultiStageStrategy initialized")

    def next(self):
        # === ПРОВЕРКА: Торговля остановлена? ===
        if self.trading_stopped:
            return  # Больше не торгуем
        
        # === 1. ОБНОВЛЕНИЕ КАПИТАЛА И ЭТАПА ===
        stage_event = self.stage_manager.update_capital(self.equity)
        
        if stage_event:
            if stage_event['event'] == 'stage_advanced':
                logger.info(f"🎉 Advanced to Stage {stage_event['new_stage']}")
            elif stage_event['event'] == 'max_drawdown_reached':
                logger.warning(f"⚠️ Max drawdown reached, reverting stage")
                self.stage_manager.revert_to_previous_stage()
            elif stage_event['event'] == 'all_stages_completed':
                logger.info(f"🏆 All stages completed! Total: ${stage_event['total_capital']:.2f}")
                self.trading_stopped = True  # Останавливаем торговлю навсегда
                return
        
        # === 2. ПОЛУЧЕНИЕ ПАРАМЕТРОВ ТЕКУЩЕГО ЭТАПА ===
        stage_params = self.stage_manager.get_current_stage_params()
        current_leverage = stage_params['leverage']
        current_risk = stage_params['risk_per_trade']
        
        # === 3. БАЗОВЫЕ ФИЛЬТРЫ ===
        if np.isnan(self.atr[-1]) or np.isnan(self.volume_ema[-1]):
            return
        
        volume_in_usd = self.data.Volume[-1] * self.data.Close[-1]
        passes_volume = volume_in_usd >= self.minVolume
        rsi_ok = 20 < self.rsi[-1] < 80
        price_in_bb = self.bb_lower[-1] < self.data.Close[-1] < self.bb_upper[-1]

        if not all([passes_volume, rsi_ok, price_in_bb]):
            return

        # === 4. СИГНАЛЫ ВХОДА ===
        bullishImpulse = (self.price_impulse[-1] >= self.priceMoveThreshold and 
                         self.data.Close[-1] > self.data.Close[-1 - self.impulsePeriod])
        volume_spike = self.data.Volume[-1] > self.volume_ema[-1] * self.volumeSpikeMultiplier
        bullishBreakout = (self.data.Close[-1] > self.local_high[-2] and volume_spike)
        macd_bullish = self.macd[-1] > self.macd_signal[-1]
        
        longCondition = ((bullishImpulse or bullishBreakout) and macd_bullish)

        bearishImpulse = (self.price_impulse[-1] >= self.priceMoveThreshold and 
                         self.data.Close[-1] < self.data.Close[-1 - self.impulsePeriod])
        bearishBreakout = (self.data.Close[-1] < self.local_low[-2] and volume_spike)
        macd_bearish = self.macd[-1] < self.macd_signal[-1]
        
        shortCondition = ((bearishImpulse or bearishBreakout) and macd_bearish)

        # === 5. УПРАВЛЕНИЕ ПОЗИЦИЕЙ ===
        if self.position:
            entry_time = self.trades[0].entry_time
            duration_hours = (self.data.index[-1] - entry_time).total_seconds() / 3600
            
            if duration_hours > self.maxTradeHours:
                self.position.close()
                return

            # Трейлинг стоп
            for trade in self.trades:
                if trade.exit_price:
                    continue

                entry_price = trade.entry_price
                sl_distance = abs(trade.entry_price - trade.sl)

                if self.position.is_long:
                    trailing_activation_price = entry_price + (sl_distance * self.trailingActivationRR)
                    if not self.trailing_active and self.data.Close[-1] > trailing_activation_price:
                        self.trailing_active = True
                    
                    if self.trailing_active:
                        new_trail_level = self.data.Close[-1] - (self.atr[-1] * self.trailingStopAtrMult)
                        if new_trail_level > 0:
                            trade.sl = max(trade.sl, new_trail_level)

                elif self.position.is_short:
                    trailing_activation_price = entry_price - (sl_distance * self.trailingActivationRR)
                    if not self.trailing_active and self.data.Close[-1] < trailing_activation_price:
                        self.trailing_active = True

                    if self.trailing_active:
                        new_trail_level = self.data.Close[-1] + (self.atr[-1] * self.trailingStopAtrMult)
                        if new_trail_level > 0:
                            trade.sl = min(trade.sl, new_trail_level)

        # === 6. НОВЫЙ ВХОД С LEVERAGE ===
        if not self.position:
            self.trailing_active = False

            current_atr = self.atr[-1]
            if np.isnan(current_atr) or current_atr <= 0:
                return

            sl_distance = current_atr * self.atrMultiplierSL
            
            # Расчет позиции с учетом leverage и риска
            risk_amount = self.equity * current_risk
            position_size_calculated = (risk_amount / sl_distance) * current_leverage
            position_size = min(position_size_calculated, 0.95)
            
            if longCondition:
                sl = self.data.Close[-1] - sl_distance
                tp1 = self.data.Close[-1] + (sl_distance * self.tp1RR)
                tp2 = self.data.Close[-1] + (sl_distance * self.tp2RR)
                tp3 = self.data.Close[-1] + (sl_distance * self.tp3RR)
                
                if sl > 0 and tp1 > 0 and tp2 > 0 and tp3 > 0 and position_size > 0.01:
                    self.buy(sl=sl, tp=tp1, size=position_size * 0.4)
                    self.buy(sl=sl, tp=tp2, size=position_size * 0.4)
                    self.buy(sl=sl, tp=tp3, size=position_size * 0.2)

            elif shortCondition:
                sl = self.data.Close[-1] + sl_distance
                tp1 = self.data.Close[-1] - (sl_distance * self.tp1RR)
                tp2 = self.data.Close[-1] - (sl_distance * self.tp2RR)
                tp3 = self.data.Close[-1] - (sl_distance * self.tp3RR)
                
                if sl > 0 and tp1 > 0 and tp2 > 0 and tp3 > 0 and position_size > 0.01:
                    self.sell(sl=sl, tp=tp1, size=position_size * 0.4)
                    self.sell(sl=sl, tp=tp2, size=position_size * 0.4)
                    self.sell(sl=sl, tp=tp3, size=position_size * 0.2)

