# risk_manager.py - АДАПТИВНОЕ УПРАВЛЕНИЕ РИСКАМИ
"""
Динамически корректирует риск на основе результатов торговли.
"""
import logging
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

class RiskManager:
    """
    Управляет рисками на основе:
    - Win Rate
    - Drawdown
    - Consecutive Losses
    - Daily P&L
    """
    
    def __init__(self, base_risk: float = 0.02, max_risk: float = 0.05):
        """
        Args:
            base_risk: Базовый риск на сделку (2% по умолчанию)
            max_risk: Максимальный риск на сделку (5% по умолчанию)
        """
        self.base_risk = base_risk
        self.max_risk = max_risk
        self.min_risk = base_risk * 0.3  # Минимум 30% от базового
        
        # История сделок
        self.trades_history = []
        self.daily_pnl = {}
        self.consecutive_losses = 0
        self.consecutive_wins = 0
        
        # Метрики
        self.total_trades = 0
        self.winning_trades = 0
        self.peak_equity = 100.0
        self.current_equity = 100.0
        
        self.logger = logging.getLogger(__name__)
    
    def update_equity(self, new_equity: float):
        """
        Обновляет текущий equity.
        
        Args:
            new_equity: Новое значение equity
        """
        self.current_equity = new_equity
        if self.current_equity > self.peak_equity:
            self.peak_equity = self.current_equity
        self.logger.debug(f"Equity updated: ${new_equity:.2f}")
    
    def record_trade(self, result: str, pnl: float, date: datetime):
        """
        Записывает результат сделки.
        
        Args:
            result: 'WIN' or 'LOSS'
            pnl: Profit/Loss (%)
            date: Дата сделки
        """
        trade_data = {
            'result': result,
            'pnl': pnl,
            'date': date
        }
        self.trades_history.append(trade_data)
        self.total_trades += 1
        
        # Обновляем счетчики
        if result == 'WIN':
            self.winning_trades += 1
            self.consecutive_wins += 1
            self.consecutive_losses = 0
        else:
            self.consecutive_wins = 0
            self.consecutive_losses += 1
        
        # Обновляем equity
        self.current_equity += pnl
        if self.current_equity > self.peak_equity:
            self.peak_equity = self.current_equity
        
        # Записываем дневную P&L
        date_key = date.date()
        if date_key not in self.daily_pnl:
            self.daily_pnl[date_key] = 0
        self.daily_pnl[date_key] += pnl
        
        self.logger.debug(f"Trade recorded: {result}, PnL: {pnl:.2f}%, Total trades: {self.total_trades}")
    
    def get_win_rate(self, last_n: int = None) -> float:
        """
        Возвращает Win Rate.
        
        Args:
            last_n: Если указано, учитываются только последние N сделок
        
        Returns:
            Win Rate (0-1)
        """
        if not self.trades_history:
            return 0.5  # Нейтральный Win Rate по умолчанию
        
        history = self.trades_history[-last_n:] if last_n else self.trades_history
        wins = sum(1 for t in history if t['result'] == 'WIN')
        total = len(history)
        
        return wins / total if total > 0 else 0.5
    
    def get_current_drawdown(self) -> float:
        """
        Возвращает текущую просадку (0-1).
        """
        if self.peak_equity == 0:
            return 0
        return (self.peak_equity - self.current_equity) / self.peak_equity
    
    def get_adaptive_risk(self) -> float:
        """
        Рассчитывает адаптивный риск на следующую сделку.
        
        Returns:
            Риск на сделку (0.006-0.05, т.е. 0.6%-5%)
        """
        risk = self.base_risk
        
        # === 1. КОРРЕКТИРОВКА НА ОСНОВЕ WIN RATE ===
        win_rate_50 = self.get_win_rate(last_n=50)
        
        if win_rate_50 > 0.60:
            # Отличный Win Rate → увеличиваем риск на 50%
            risk *= 1.5
            self.logger.debug(f"Win Rate {win_rate_50:.1%} > 60% → Risk +50%")
        elif win_rate_50 < 0.45:
            # Плохой Win Rate → уменьшаем риск на 50%
            risk *= 0.5
            self.logger.debug(f"Win Rate {win_rate_50:.1%} < 45% → Risk -50%")
        
        # === 2. КОРРЕКТИРОВКА НА ОСНОВЕ DRAWDOWN ===
        current_dd = self.get_current_drawdown()
        
        if current_dd > 0.15:
            # Большая просадка (>15%) → уменьшаем риск на 70%
            risk *= 0.3
            self.logger.warning(f"High Drawdown {current_dd:.1%} → Risk -70%")
        elif current_dd > 0.10:
            # Средняя просадка (>10%) → уменьшаем риск на 50%
            risk *= 0.5
            self.logger.warning(f"Medium Drawdown {current_dd:.1%} → Risk -50%")
        
        # === 3. КОРРЕКТИРОВКА НА ОСНОВЕ CONSECUTIVE LOSSES ===
        if self.consecutive_losses >= 5:
            # 5+ убытков подряд → уменьшаем риск на 60%
            risk *= 0.4
            self.logger.warning(f"{self.consecutive_losses} consecutive losses → Risk -60%")
        elif self.consecutive_losses >= 3:
            # 3-4 убытка подряд → уменьшаем риск на 30%
            risk *= 0.7
            self.logger.warning(f"{self.consecutive_losses} consecutive losses → Risk -30%")
        
        # === 4. КОРРЕКТИРОВКА НА ОСНОВЕ CONSECUTIVE WINS ===
        if self.consecutive_wins >= 5:
            # 5+ побед подряд → увеличиваем риск на 20%
            risk *= 1.2
            self.logger.info(f"{self.consecutive_wins} consecutive wins → Risk +20%")
        
        # === 5. ОГРАНИЧЕНИЯ ===
        risk = max(self.min_risk, min(self.max_risk, risk))
        
        self.logger.debug(f"Adaptive risk calculated: {risk:.2%}")
        return risk
    
    def should_pause_trading(self, hours: int = 4) -> bool:
        """
        Определяет, нужно ли приостановить торговлю.
        
        Args:
            hours: Количество часов паузы
        
        Returns:
            True если нужно приостановить
        """
        # Пауза при большой просадке
        if self.get_current_drawdown() > 0.20:
            self.logger.warning("PAUSE: Drawdown > 20%")
            return True
        
        # Пауза при 7+ убытках подряд
        if self.consecutive_losses >= 7:
            self.logger.warning(f"PAUSE: {self.consecutive_losses} consecutive losses")
            return True
        
        # Пауза при плохом Win Rate за последние 20 сделок
        if self.total_trades >= 20:
            recent_wr = self.get_win_rate(last_n=20)
            if recent_wr < 0.30:
                self.logger.warning(f"PAUSE: Recent Win Rate {recent_wr:.1%} < 30%")
                return True
        
        return False
    
    def get_max_daily_loss_reached(self, max_daily_loss: float = 0.05) -> bool:
        """
        Проверяет, достигнут ли максимальный дневной убыток.
        
        Args:
            max_daily_loss: Максимальный дневной убыток (5% по умолчанию)
        
        Returns:
            True если лимит достигнут
        """
        today = datetime.now().date()
        today_pnl = self.daily_pnl.get(today, 0)
        
        if today_pnl < -max_daily_loss * 100:
            self.logger.warning(f"Daily loss limit reached: {today_pnl:.2f}%")
            return True
        
        return False
    
    def get_statistics(self) -> dict:
        """
        Возвращает текущую статистику.
        """
        return {
            'total_trades': self.total_trades,
            'winning_trades': self.winning_trades,
            'win_rate': self.get_win_rate(),
            'win_rate_last_50': self.get_win_rate(last_n=50),
            'consecutive_wins': self.consecutive_wins,
            'consecutive_losses': self.consecutive_losses,
            'current_equity': round(self.current_equity, 2),
            'peak_equity': round(self.peak_equity, 2),
            'current_drawdown': round(self.get_current_drawdown() * 100, 2),
            'adaptive_risk': round(self.get_adaptive_risk() * 100, 2),
            'should_pause': self.should_pause_trading()
        }

