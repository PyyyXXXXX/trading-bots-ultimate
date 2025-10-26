# optimizer.py - ОПТИМИЗАТОР ДЛЯ ADAPTIVE TRADER
import logging
from backtesting import Backtest
from skopt import gp_minimize
from skopt.space import Real, Integer
from skopt.utils import use_named_args
import pandas as pd
import numpy as np
from adaptive_strategy import AdaptiveTraderStrategy
from data_loader import fetch_data

logger = logging.getLogger(__name__)

# Лимиты данных для разных таймфреймов
TIMEFRAME_LIMITS = {
    '3m': (800, 30),
    '5m': (600, 25),
    '15m': (500, 20),
    '30m': (400, 18),
    '1h': (350, 15),
    '4h': (250, 12),
}

def run_adaptive_optimization(symbol: str, timeframe: str, mode: str = 'balanced', initial_capital: float = 10000) -> tuple:
    """
    Оптимизация АДАПТИВНОЙ стратегии.
    
    Args:
        symbol: Торговая пара
        timeframe: Таймфрейм
        mode: Режим ('conservative', 'balanced', 'aggressive')
        initial_capital: Начальный капитал
    
    Returns:
        (stats_dict, best_params_dict)
    """
    try:
        logger.info(f"Starting optimization: {symbol} on {timeframe}, mode: {mode}, capital: ${initial_capital}")
        
        # Загрузка данных
        limit, iterations = TIMEFRAME_LIMITS.get(timeframe, (500, 20))
        df = fetch_data(symbol, timeframe, limit=limit)
        
        if df is None or len(df) < 100:
            logger.error(f"Insufficient data for {symbol} on {timeframe}")
            return None, None
        
        # Пространство параметров
        space = [
            Real(1.0, 4.0, name='volatilityThreshold'),
            Real(2.0, 5.0, name='volumeSpikeMultiplier'),
            Real(1.0, 3.0, name='priceMoveThreshold'),
            Integer(5, 20, name='lookbackMinutes'),
            Integer(8, 20, name='impulsePeriod'),
            Integer(20, 60, name='atrPeriod'),
            Real(1.2, 2.5, name='atrMultiplierSL'),
            Real(1.5, 2.5, name='tp1RR'),
            Real(2.5, 4.0, name='tp2RR'),
            Real(4.0, 6.0, name='tp3RR'),
        ]
        
        # Настройка базового риска по режиму
        base_risk_map = {
            'conservative': 0.01,  # 1%
            'balanced': 0.02,      # 2%
            'aggressive': 0.03,    # 3%
        }
        base_risk = base_risk_map.get(mode, 0.02)
        
        @use_named_args(space)
        def objective(**params):
            try:
                bt = Backtest(df, AdaptiveTraderStrategy, cash=initial_capital, commission=0.0004)
                
                # Устанавливаем параметры
                for key, value in params.items():
                    setattr(bt._strategy, key, value)
                
                bt._strategy.base_risk_per_trade = base_risk
                
                stats = bt.run()
                
                # Целевая функция: Sharpe Ratio с учетом Win Rate
                sharpe = stats.get('Sharpe Ratio', 0)
                win_rate = stats.get('Win Rate [%]', 0) / 100
                
                # Штраф за малое количество сделок
                num_trades = stats.get('# Trades', 0)
                if num_trades < 5:
                    return 1000  # Плохой результат
                
                # Комбинированная метрика
                score = -(sharpe * (1 + win_rate))
                return score
                
            except Exception as e:
                logger.error(f"Optimization iteration error: {e}")
                return 1000
        
        # Оптимизация
        logger.info(f"Running {iterations} optimization iterations...")
        result = gp_minimize(objective, space, n_calls=iterations, random_state=42, n_initial_points=5, verbose=False)
        
        # Лучшие параметры
        best_params = {space[i].name: result.x[i] for i in range(len(space))}
        
        # Финальный запуск с лучшими параметрами
        bt = Backtest(df, AdaptiveTraderStrategy, cash=initial_capital, commission=0.0004)
        for key, value in best_params.items():
            setattr(bt._strategy, key, value)
        bt._strategy.base_risk_per_trade = base_risk
        
        stats = bt.run()
        
        # Формирование результата
        stats_dict = {
            'Return [%]': round(stats.get('Return [%]', 0), 2),
            'Sharpe Ratio': round(stats.get('Sharpe Ratio', 0), 2),
            'Max. Drawdown [%]': round(stats.get('Max. Drawdown [%]', 0), 2),
            'Win Rate [%]': round(stats.get('Win Rate [%]', 0), 2),
            '# Trades': int(stats.get('# Trades', 0)),
            'Avg. Trade [%]': round(stats.get('Avg. Trade [%]', 0), 2) if 'Avg. Trade [%]' in stats else 0,
        }
        
        logger.info(f"Optimization complete: Return {stats_dict['Return [%]']}%, Sharpe {stats_dict['Sharpe Ratio']}")
        return stats_dict, best_params
        
    except Exception as e:
        logger.error(f"Optimization error for {symbol}: {e}", exc_info=True)
        return None, None


def run_quick_optimization(symbol: str, timeframe: str, mode: str = 'balanced', initial_capital: float = 10000) -> tuple:
    """
    Быстрая оптимизация (меньше итераций).
    """
    try:
        logger.info(f"Quick optimization: {symbol} on {timeframe}")
        
        limit, _ = TIMEFRAME_LIMITS.get(timeframe, (500, 20))
        df = fetch_data(symbol, timeframe, limit=limit)
        
        if df is None or len(df) < 100:
            return None, None
        
        # Используем дефолтные параметры
        bt = Backtest(df, AdaptiveTraderStrategy, cash=initial_capital, commission=0.0004)
        
        base_risk_map = {
            'conservative': 0.01,
            'balanced': 0.02,
            'aggressive': 0.03,
        }
        bt._strategy.base_risk_per_trade = base_risk_map.get(mode, 0.02)
        
        stats = bt.run()
        
        stats_dict = {
            'Return [%]': round(stats.get('Return [%]', 0), 2),
            'Sharpe Ratio': round(stats.get('Sharpe Ratio', 0), 2),
            'Max. Drawdown [%]': round(stats.get('Max. Drawdown [%]', 0), 2),
            'Win Rate [%]': round(stats.get('Win Rate [%]', 0), 2),
            '# Trades': int(stats.get('# Trades', 0)),
            'Avg. Trade [%]': round(stats.get('Avg. Trade [%]', 0), 2) if 'Avg. Trade [%]' in stats else 0,
        }
        
        return stats_dict, {}
        
    except Exception as e:
        logger.error(f"Quick optimization error: {e}")
        return None, None

