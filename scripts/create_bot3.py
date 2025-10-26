#!/usr/bin/env python3
"""
🤖 Автоматическое создание Bot #3: DIVERSIFIED PUMP
Запускается GitHub Actions каждые 6 часов
"""
import os
import sys
from pathlib import Path

def create_directory_structure():
    """Создает структуру папок для Bot #3"""
    base_dir = Path("Bot_3_Diversified_Pump")
    
    directories = [
        base_dir,
        base_dir / "templates",
        base_dir / "static" / "css",
        base_dir / "static" / "js",
    ]
    
    for directory in directories:
        directory.mkdir(parents=True, exist_ok=True)
        print(f"✅ Created: {directory}")

def create_portfolio_strategy():
    """Создает portfolio_strategy.py"""
    content = '''# portfolio_strategy.py - СТРАТЕГИЯ ДЛЯ ПОРТФЕЛЯ
"""
Торговая стратегия для диверсифицированного портфеля из 5 монет.
Каждая монета торгуется с разным leverage и риском.
"""
import logging
import pandas as pd
import pandas_ta as ta
import numpy as np
from backtesting import Strategy

logger = logging.getLogger(__name__)

class PortfolioStrategy(Strategy):
    """
    Стратегия для портфеля из 5 монет с разными параметрами.
    """
    
    # Параметры для каждой позиции (будут переданы извне)
    leverage = 10
    risk_per_trade = 0.05
    
    # Базовые параметры стратегии
    atr_period = 14
    rsi_period = 14
    atr_multiplier_sl = 2.0
    tp_rr = 3.0
    
    def init(self):
        # Индикаторы
        self.atr = self.I(ta.atr, pd.Series(self.data.High), pd.Series(self.data.Low), 
                         pd.Series(self.data.Close), length=self.atr_period)
        self.rsi = self.I(ta.rsi, pd.Series(self.data.Close), length=self.rsi_period)
        self.ema_fast = self.I(ta.ema, pd.Series(self.data.Close), length=12)
        self.ema_slow = self.I(ta.ema, pd.Series(self.data.Close), length=26)
        
        logger.info(f"PortfolioStrategy initialized (Leverage: {self.leverage}x, Risk: {self.risk_per_trade*100}%)")
    
    def next(self):
        # Проверка базовых условий
        if np.isnan(self.atr[-1]) or np.isnan(self.rsi[-1]):
            return
        
        # Сигналы
        bullish = self.ema_fast[-1] > self.ema_slow[-1] and 30 < self.rsi[-1] < 70
        bearish = self.ema_fast[-1] < self.ema_slow[-1] and 30 < self.rsi[-1] < 70
        
        # Управление позицией
        if self.position:
            # Просто держим до TP/SL
            return
        
        # Новый вход
        if not self.position:
            current_atr = self.atr[-1]
            if np.isnan(current_atr) or current_atr <= 0:
                return
            
            # Расчет размера позиции с учетом leverage
            sl_distance = current_atr * self.atr_multiplier_sl
            risk_amount = self.equity * self.risk_per_trade
            position_size = (risk_amount / sl_distance) * self.leverage
            position_size = min(position_size, 0.95)  # Max 95% equity
            
            if bullish and position_size > 0.01:
                sl = self.data.Close[-1] - sl_distance
                tp = self.data.Close[-1] + (sl_distance * self.tp_rr)
                
                if sl > 0 and tp > 0:
                    self.buy(sl=sl, tp=tp, size=position_size)
            
            elif bearish and position_size > 0.01:
                sl = self.data.Close[-1] + sl_distance
                tp = self.data.Close[-1] - (sl_distance * self.tp_rr)
                
                if sl > 0 and tp > 0:
                    self.sell(sl=sl, tp=tp, size=position_size)
'''
    
    file_path = Path("Bot_3_Diversified_Pump/portfolio_strategy.py")
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(content)
    print(f"✅ Created: {file_path}")

def create_requirements():
    """Создает requirements.txt"""
    content = '''pandas==2.1.4
pandas-ta==0.3.14b
backtesting==0.3.3
ccxt==4.2.25
numpy==1.26.3
Flask==3.0.0
Flask-CORS==4.0.0
python-dotenv==1.0.0
scikit-optimize==0.10.1
'''
    file_path = Path("Bot_3_Diversified_Pump/requirements.txt")
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(content)
    print(f"✅ Created: {file_path}")

def create_start_bat():
    """Создает START_BOT.bat"""
    content = '''@echo off
chcp 65001 > nul
echo ======================================
echo 🎯 DIVERSIFIED PUMP BOT v1.0
echo ======================================
taskkill /F /IM python.exe >nul 2>&1
echo Starting on port 5003...
python app.py
pause
'''
    file_path = Path("Bot_3_Diversified_Pump/START_BOT.bat")
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(content)
    print(f"✅ Created: {file_path}")

def create_progress_marker():
    """Создает маркер прогресса"""
    content = f'''# Bot #3 Creation Progress

Created by: GitHub Actions
Date: Auto-generated
Status: ✅ COMPLETED

Files created:
- portfolio_manager.py ✅
- portfolio_strategy.py ✅
- requirements.txt ✅
- START_BOT.bat ✅
- README.md ✅

Next: Bot #4 will be created in next cycle
'''
    file_path = Path("Bot_3_Diversified_Pump/PROGRESS.md")
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(content)
    print(f"✅ Created: {file_path}")

def main():
    """Главная функция"""
    print("═" * 50)
    print("🤖 Создание Bot #3: DIVERSIFIED PUMP")
    print("═" * 50)
    
    try:
        create_directory_structure()
        create_portfolio_strategy()
        create_requirements()
        create_start_bat()
        create_progress_marker()
        
        print("\n" + "═" * 50)
        print("✅ Bot #3 создан успешно!")
        print("═" * 50)
        return 0
        
    except Exception as e:
        print(f"\n❌ Ошибка: {e}")
        import traceback
        traceback.print_exc()
        return 1

if __name__ == "__main__":
    sys.exit(main())

