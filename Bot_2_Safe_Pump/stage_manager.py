# stage_manager.py - УПРАВЛЕНИЕ ЭТАПАМИ РАЗГОНА
"""
Управляет переходом между этапами разгона депозита.
Каждый этап имеет свои параметры риска и leverage.
"""
import logging
from typing import Dict, Optional
from datetime import datetime

logger = logging.getLogger(__name__)

class StageManager:
    """
    Управляет 4 этапами разгона депозита:
    
    Stage 1: $100 → $200   (Leverage 5x, Risk 5%)
    Stage 2: $200 → $400   (Leverage 8x, Risk 6%)
    Stage 3: $400 → $800   (Leverage 10x, Risk 7%)
    Stage 4: $800 → $1200+ (Leverage 12x, Risk 8%)
    """
    
    STAGES = {
        1: {
            'name': 'Stage 1: Foundation',
            'target_capital': 200.0,
            'leverage': 5,
            'risk_per_trade': 0.05,  # 5%
            'max_drawdown': 0.30,    # 30%
            'profit_lock_percent': 0.50,  # 50% прибыли в безопасное место
            'description': '$100 → $200 | Conservative start'
        },
        2: {
            'name': 'Stage 2: Growth',
            'target_capital': 400.0,
            'leverage': 8,
            'risk_per_trade': 0.06,  # 6%
            'max_drawdown': 0.25,
            'profit_lock_percent': 0.50,
            'description': '$200 → $400 | Moderate growth'
        },
        3: {
            'name': 'Stage 3: Acceleration',
            'target_capital': 800.0,
            'leverage': 10,
            'risk_per_trade': 0.07,  # 7%
            'max_drawdown': 0.20,
            'profit_lock_percent': 0.50,
            'description': '$400 → $800 | Aggressive growth'
        },
        4: {
            'name': 'Stage 4: Final Push',
            'target_capital': 1200.0,
            'leverage': 12,
            'risk_per_trade': 0.08,  # 8%
            'max_drawdown': 0.15,
            'profit_lock_percent': 0.50,
            'description': '$800 → $1200+ | Maximum growth'
        }
    }
    
    def __init__(self, initial_capital: float = 100.0):
        """
        Args:
            initial_capital: Начальный капитал
        """
        self.initial_capital = initial_capital
        self.current_capital = initial_capital
        self.safe_capital = 0.0  # Зафиксированный капитал
        self.current_stage = 1
        self.stage_start_capital = initial_capital
        self.stage_start_time = datetime.now()
        self.stage_history = []
        self.logger = logging.getLogger(__name__)
        
        self.logger.info(f"StageManager initialized: Initial capital ${initial_capital}")
    
    def get_current_stage_params(self) -> Dict:
        """Возвращает параметры текущего этапа."""
        return self.STAGES[self.current_stage].copy()
    
    def update_capital(self, new_capital: float) -> Optional[Dict]:
        """
        Обновляет текущий капитал и проверяет переход на следующий этап.
        
        Args:
            new_capital: Новый размер капитала
        
        Returns:
            dict если произошел переход на новый этап, иначе None
        """
        self.current_capital = new_capital
        stage_params = self.get_current_stage_params()
        target = stage_params['target_capital']
        
        # Проверка достижения цели этапа
        if self.current_capital >= target:
            return self._advance_to_next_stage()
        
        # Проверка просадки
        drawdown = (self.stage_start_capital - self.current_capital) / self.stage_start_capital
        max_dd = stage_params['max_drawdown']
        
        if drawdown > max_dd:
            self.logger.warning(f"Stage {self.current_stage}: Drawdown {drawdown:.1%} > {max_dd:.1%}")
            return {
                'event': 'max_drawdown_reached',
                'stage': self.current_stage,
                'drawdown': drawdown,
                'action': 'revert_to_previous_stage'
            }
        
        return None
    
    def _advance_to_next_stage(self) -> Dict:
        """Переход на следующий этап."""
        old_stage = self.current_stage
        old_capital = self.stage_start_capital
        
        # Фиксируем часть прибыли
        profit = self.current_capital - self.stage_start_capital
        profit_lock = self.get_current_stage_params()['profit_lock_percent']
        locked_profit = profit * profit_lock
        self.safe_capital += locked_profit
        self.current_capital -= locked_profit
        
        # Записываем историю
        duration = (datetime.now() - self.stage_start_time).days
        self.stage_history.append({
            'stage': old_stage,
            'start_capital': old_capital,
            'end_capital': self.current_capital,
            'profit': profit,
            'profit_locked': locked_profit,
            'duration_days': duration,
            'completed_at': datetime.now()
        })
        
        # Переходим на следующий этап
        if self.current_stage < 4:
            self.current_stage += 1
            self.stage_start_capital = self.current_capital
            self.stage_start_time = datetime.now()
            
            self.logger.info(
                f"🎉 Stage {old_stage} → Stage {self.current_stage}! "
                f"Capital: ${self.current_capital:.2f}, Safe: ${self.safe_capital:.2f}"
            )
            
            return {
                'event': 'stage_advanced',
                'old_stage': old_stage,
                'new_stage': self.current_stage,
                'current_capital': self.current_capital,
                'safe_capital': self.safe_capital,
                'profit_locked': locked_profit
            }
        else:
            # Завершение всех этапов
            self.logger.info(f"🏆 All stages completed! Total: ${self.current_capital + self.safe_capital:.2f}")
            return {
                'event': 'all_stages_completed',
                'total_capital': self.current_capital + self.safe_capital,
                'safe_capital': self.safe_capital,
                'roi': ((self.current_capital + self.safe_capital) / self.initial_capital - 1) * 100
            }
    
    def revert_to_previous_stage(self):
        """Откат на предыдущий этап при просадке."""
        if self.current_stage > 1:
            old_stage = self.current_stage
            self.current_stage -= 1
            self.stage_start_capital = self.current_capital
            self.stage_start_time = datetime.now()
            
            self.logger.warning(f"⚠️ Reverted: Stage {old_stage} → Stage {self.current_stage}")
        else:
            self.logger.warning(f"⚠️ Already at Stage 1, cannot revert further")
    
    def get_statistics(self) -> Dict:
        """Возвращает текущую статистику."""
        total_capital = self.current_capital + self.safe_capital
        roi = ((total_capital / self.initial_capital) - 1) * 100
        stage_params = self.get_current_stage_params()
        progress = (self.current_capital / stage_params['target_capital']) * 100
        
        return {
            'current_stage': self.current_stage,
            'stage_name': stage_params['name'],
            'current_capital': round(self.current_capital, 2),
            'safe_capital': round(self.safe_capital, 2),
            'total_capital': round(total_capital, 2),
            'initial_capital': self.initial_capital,
            'roi': round(roi, 2),
            'stage_progress': round(progress, 1),
            'target_capital': stage_params['target_capital'],
            'leverage': stage_params['leverage'],
            'risk_per_trade': stage_params['risk_per_trade'] * 100,
            'stages_completed': len(self.stage_history),
            'stage_params': stage_params
        }
    
    def get_stage_history(self) -> list:
        """Возвращает историю пройденных этапов."""
        return self.stage_history.copy()

