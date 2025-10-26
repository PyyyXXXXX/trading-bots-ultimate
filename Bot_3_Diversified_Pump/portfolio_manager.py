# portfolio_manager.py - УПРАВЛЕНИЕ ПОРТФЕЛЕМ
"""
Управляет портфелем из 5 монет с разными leverage.
"""
import logging
from typing import Dict, List
from datetime import datetime

logger = logging.getLogger(__name__)

class PortfolioManager:
    """Управляет диверсифицированным портфелем монет."""
    
    PORTFOLIO_ALLOCATION = {
        'coin_1': {'allocation': 0.20, 'leverage': 8,  'risk': 0.08},
        'coin_2': {'allocation': 0.20, 'leverage': 10, 'risk': 0.06},
        'coin_3': {'allocation': 0.20, 'leverage': 12, 'risk': 0.07},
        'coin_4': {'allocation': 0.20, 'leverage': 15, 'risk': 0.05},
        'coin_5': {'allocation': 0.20, 'leverage': 20, 'risk': 0.10},
    }
    
    def __init__(self, initial_capital: float = 100.0):
        self.initial_capital = initial_capital
        self.positions = {}
        self.total_capital = initial_capital
        self.logger = logging.getLogger(__name__)
        
        for coin_id, config in self.PORTFOLIO_ALLOCATION.items():
            self.positions[coin_id] = {
                'symbol': None,
                'capital': initial_capital * config['allocation'],
                'leverage': config['leverage'],
                'risk': config['risk'],
                'status': 'active',
                'pnl': 0.0
            }
        
        self.logger.info(f"Portfolio initialized: ${initial_capital}, 5 positions")
    
    def assign_coins(self, coins: List[str]):
        """Назначает монеты для портфеля."""
        for i, coin_id in enumerate(self.positions.keys()):
            if i < len(coins):
                self.positions[coin_id]['symbol'] = coins[i]
                self.logger.info(f"{coin_id}: {coins[i]} assigned")
    
    def update_position(self, coin_id: str, new_capital: float):
        """Обновляет капитал позиции."""
        if coin_id in self.positions:
            self.positions[coin_id]['capital'] = new_capital
            self.positions[coin_id]['pnl'] = new_capital - (self.initial_capital * self.PORTFOLIO_ALLOCATION[coin_id]['allocation'])
            self._recalculate_total()
    
    def mark_liquidated(self, coin_id: str):
        """Отмечает позицию как ликвидированную."""
        if coin_id in self.positions:
            self.positions[coin_id]['status'] = 'liquidated'
            self.positions[coin_id]['capital'] = 0.0
            self._recalculate_total()
            self.logger.warning(f"{coin_id} liquidated!")
    
    def _recalculate_total(self):
        """Пересчитывает общий капитал."""
        self.total_capital = sum(p['capital'] for p in self.positions.values())
    
    def get_statistics(self) -> Dict:
        """Возвращает статистику портфеля."""
        active = sum(1 for p in self.positions.values() if p['status'] == 'active')
        liquidated = sum(1 for p in self.positions.values() if p['status'] == 'liquidated')
        total_pnl = sum(p['pnl'] for p in self.positions.values())
        roi = (self.total_capital / self.initial_capital - 1) * 100
        
        return {
            'total_capital': round(self.total_capital, 2),
            'initial_capital': self.initial_capital,
            'total_pnl': round(total_pnl, 2),
            'roi': round(roi, 2),
            'active_positions': active,
            'liquidated_positions': liquidated,
            'positions': self.positions
        }

