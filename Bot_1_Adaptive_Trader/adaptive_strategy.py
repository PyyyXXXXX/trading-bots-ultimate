# adaptive_strategy.py - УМНАЯ АДАПТИВНАЯ СТРАТЕГИЯ v1.0
"""
Интегрирует все умные компоненты:
- MarketAnalyzer (определение режима рынка)
- EntryScorer (оценка качества входа)
- RiskManager (адаптивное управление рисками)
"""
import logging
import pandas as pd
import pandas_ta as ta
import numpy as np
from backtesting import Strategy
from data_loader import fetch_daily_data_for_volatility
from market_analyzer import MarketAnalyzer
from entry_scorer import EntryScorer
from risk_manager import RiskManager

logger = logging.getLogger(__name__)

def custom_price_impulse(series, n):
    """Расчет импульса цены."""
    price_lookback_ago = pd.Series(series).shift(n)
    impulse = (pd.Series(series) - price_lookback_ago).abs()
    return (impulse / price_lookback_ago.replace(0, np.nan) * 100).fillna(0)

class AdaptiveTraderStrategy(Strategy):
    """
    🧠 УМНАЯ АДАПТИВНАЯ СТРАТЕГИЯ
    
    Ключевые особенности:
    1. Определяет режим рынка и адаптирует параметры
    2. Оценивает качество входа (Score 0-100)
    3. Динамически корректирует риск
    4. НЕ входит импульсивно - только качественные сделки
    5. Учится на своих ошибках
    """
    
    # === БАЗОВЫЕ ПАРАМЕТРЫ ===
    volatilityThreshold = 3.0
    minVolume = 200000.0
    volumeSpikeMultiplier = 3.5
    priceMoveThreshold = 1.8
    lookbackMinutes = 8
    impulsePeriod = 12
    atrPeriod = 42
    
    # === ПАРАМЕТРЫ УПРАВЛЕНИЯ РИСКАМИ ===
    base_risk_per_trade = 0.02  # 2% базовый риск
    max_risk_per_trade = 0.05   # 5% максимальный риск
    atrMultiplierSL = 1.8
    tp1RR = 1.8
    tp2RR = 3.2
    tp3RR = 5.0
    trailingActivationRR = 0.8
    trailingStopAtrMult = 1.2
    maxTradeHours = 24
    
    # === SMART FILTERS ===
    min_entry_score = 70  # Минимальный балл для входа
    max_daily_loss = 0.05  # Максимальный дневной убыток (5%)
    max_drawdown_pause = 0.20  # Пауза при просадке >20%

    def init(self):
        # === УМНЫЕ КОМПОНЕНТЫ ===
        self.market_analyzer = MarketAnalyzer(atr_period=14, adx_period=14)
        self.entry_scorer = EntryScorer()
        self.risk_manager = RiskManager(
            base_risk=self.base_risk_per_trade,
            max_risk=self.max_risk_per_trade
        )
        
        # Инициализация equity для RiskManager
        self.risk_manager.update_equity(100.0)  # Начальный капитал
        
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
        
        # === ФИЛЬТР ВОЛАТИЛЬНОСТИ ===
        days_needed = (self.data.index[-1] - self.data.index[0]).days + 2
        daily_vol_df = fetch_daily_data_for_volatility(self.symbol, days_needed)
        
        if daily_vol_df is not None and not daily_vol_df.empty:
            df_copy = self.data.df.copy()
            df_copy['date'] = df_copy.index.date
            daily_vol_df['dailyVolatility_shifted'] = daily_vol_df['dailyVolatility'].shift(1)
            merged_df = pd.merge(df_copy, daily_vol_df, left_on='date', right_on='timestamp', how='left')
            merged_df.index = df_copy.index
            self.daily_volatility = merged_df['dailyVolatility_shifted'].ffill().bfill().values
        else:
            self.daily_volatility = np.full(len(self.data.Close), self.volatilityThreshold + 1)
        
        # === СОСТОЯНИЕ СТРАТЕГИИ ===
        self.trailing_active = False
        self.current_market_regime = None
        self.last_entry_score = 0
        
        logger.info("AdaptiveTraderStrategy initialized successfully")

    def next(self):
        # === 0. ОБНОВЛЕНИЕ EQUITY В RISK MANAGER ===
        self.risk_manager.update_equity(self.equity)
        
        # === 1. ПРОВЕРКА БАЗОВЫХ УСЛОВИЙ ===
        if (np.isnan(self.daily_volatility[-1]) or np.isnan(self.atr[-1]) or 
            np.isnan(self.volume_ema[-1])):
            return

        # === 2. ПРОВЕРКА ПАУЗЫ ТОРГОВЛИ ===
        if self.risk_manager.should_pause_trading():
            logger.warning("Trading PAUSED by Risk Manager")
            return
        
        if self.risk_manager.get_max_daily_loss_reached(self.max_daily_loss):
            logger.warning("Daily loss limit reached - no new trades")
            return

        # === 3. АНАЛИЗ РЕЖИМА РЫНКА ===
        df = self.data.df
        self.current_market_regime = self.market_analyzer.detect_regime(df)
        regime_params = self.market_analyzer.get_regime_strategy_params(
            self.current_market_regime['regime']
        )
        
        logger.debug(f"Market regime: {self.current_market_regime['regime']}, "
                    f"Trend: {self.current_market_regime['trend_direction']}")

        # === 4. БАЗОВЫЕ ФИЛЬТРЫ ===
        passes_volatility = self.daily_volatility[-1] >= self.volatilityThreshold
        volume_in_usd = self.data.Volume[-1] * self.data.Close[-1]
        passes_volume = volume_in_usd >= self.minVolume
        rsi_ok = 20 < self.rsi[-1] < 80
        price_in_bb = self.bb_lower[-1] < self.data.Close[-1] < self.bb_upper[-1]

        if not all([passes_volatility, passes_volume, rsi_ok, price_in_bb]):
            return

        # === 5. СИГНАЛЫ ВХОДА ===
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

        # === 6. УПРАВЛЕНИЕ ПОЗИЦИЕЙ ===
        if self.position:
            entry_time = self.trades[0].entry_time
            duration_hours = (self.data.index[-1] - entry_time).total_seconds() / 3600
            
            # Выход по времени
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

        # === 7. НОВЫЙ ВХОД (УМНАЯ ЛОГИКА) ===
        if not self.position:
            self.trailing_active = False

            current_atr = self.atr[-1]
            if np.isnan(current_atr) or current_atr <= 0:
                return

            # Проверяем Long
            if longCondition:
                # Оценка качества входа
                win_rate = self.risk_manager.get_win_rate()
                entry_score_data = self.entry_scorer.calculate_score(
                    df, is_long=True, 
                    market_regime=self.current_market_regime,
                    win_rate_history=win_rate
                )
                
                self.last_entry_score = entry_score_data['total_score']
                
                # Входим ТОЛЬКО если Score >= 70
                if not entry_score_data['should_enter']:
                    logger.info(f"SKIP Long: Entry score {self.last_entry_score:.1f} < {self.min_entry_score}")
                    return
                
                logger.info(f"ENTER Long: Score {self.last_entry_score:.1f}, Regime: {self.current_market_regime['regime']}")
                
                # Адаптивный риск
                adaptive_risk = self.risk_manager.get_adaptive_risk()
                
                # Корректируем параметры под режим рынка
                sl_mult = regime_params['atr_multiplier_sl']
                tp1_rr = regime_params['tp1_rr']
                tp2_rr = regime_params['tp2_rr']
                tp3_rr = regime_params['tp3_rr']
                position_mult = regime_params['position_size_mult']
                
                sl_distance = current_atr * sl_mult
                risk_amount = self.equity * adaptive_risk
                position_size_calculated = (risk_amount / sl_distance) * position_mult
                position_size = min(position_size_calculated, 0.95)
                
                sl = self.data.Close[-1] - sl_distance
                tp1 = self.data.Close[-1] + (sl_distance * tp1_rr)
                tp2 = self.data.Close[-1] + (sl_distance * tp2_rr)
                tp3 = self.data.Close[-1] + (sl_distance * tp3_rr)
                
                if sl > 0 and tp1 > 0 and tp2 > 0 and tp3 > 0 and position_size > 0.01:
                    self.buy(sl=sl, tp=tp1, size=position_size * 0.4)
                    self.buy(sl=sl, tp=tp2, size=position_size * 0.4)
                    self.buy(sl=sl, tp=tp3, size=position_size * 0.2)

            # Проверяем Short
            elif shortCondition:
                win_rate = self.risk_manager.get_win_rate()
                entry_score_data = self.entry_scorer.calculate_score(
                    df, is_long=False, 
                    market_regime=self.current_market_regime,
                    win_rate_history=win_rate
                )
                
                self.last_entry_score = entry_score_data['total_score']
                
                if not entry_score_data['should_enter']:
                    logger.info(f"SKIP Short: Entry score {self.last_entry_score:.1f} < {self.min_entry_score}")
                    return
                
                logger.info(f"ENTER Short: Score {self.last_entry_score:.1f}, Regime: {self.current_market_regime['regime']}")
                
                adaptive_risk = self.risk_manager.get_adaptive_risk()
                
                sl_mult = regime_params['atr_multiplier_sl']
                tp1_rr = regime_params['tp1_rr']
                tp2_rr = regime_params['tp2_rr']
                tp3_rr = regime_params['tp3_rr']
                position_mult = regime_params['position_size_mult']
                
                sl_distance = current_atr * sl_mult
                risk_amount = self.equity * adaptive_risk
                position_size_calculated = (risk_amount / sl_distance) * position_mult
                position_size = min(position_size_calculated, 0.95)
                
                sl = self.data.Close[-1] + sl_distance
                tp1 = self.data.Close[-1] - (sl_distance * tp1_rr)
                tp2 = self.data.Close[-1] - (sl_distance * tp2_rr)
                tp3 = self.data.Close[-1] - (sl_distance * tp3_rr)
                
                if sl > 0 and tp1 > 0 and tp2 > 0 and tp3 > 0 and position_size > 0.01:
                    self.sell(sl=sl, tp=tp1, size=position_size * 0.4)
                    self.sell(sl=sl, tp=tp2, size=position_size * 0.4)
                    self.sell(sl=sl, tp=tp3, size=position_size * 0.2)

