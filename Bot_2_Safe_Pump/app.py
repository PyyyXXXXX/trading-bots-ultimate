# app.py - SAFE PUMP WEB APP (Port: 5002)
from flask import Flask, render_template, jsonify, request
from flask_cors import CORS
import threading
import uuid
import time
import logging
import pandas as pd
import numpy as np
from stage_manager import StageManager

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('safe_pump.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

app = Flask(__name__)
CORS(app)

# Хранилище сессий
sessions = {}

@app.route('/')
def index():
    """Главная страница."""
    return render_template('index.html')

@app.route('/start_pump', methods=['POST'])
def start_pump():
    """Запуск разгона депозита."""
    try:
        data = request.get_json()
        initial_capital = data.get('initial_capital', 100.0)
        symbol = data.get('symbol', 'BTCUSDT')
        
        session_id = str(uuid.uuid4())
        stage_manager = StageManager(initial_capital=initial_capital)
        
        sessions[session_id] = {
            'stage_manager': stage_manager,
            'symbol': symbol,
            'status': 'running',
            'start_time': time.time()
        }
        
        logger.info(f"Pump started: session={session_id}, capital=${initial_capital}")
        return jsonify({'session_id': session_id})
        
    except Exception as e:
        logger.error(f"Error starting pump: {e}", exc_info=True)
        return jsonify({'error': str(e)}), 500

@app.route('/pump_status/<session_id>', methods=['GET'])
def pump_status(session_id):
    """Статус разгона."""
    try:
        if session_id not in sessions:
            return jsonify({'error': 'Session not found'}), 404
        
        session_data = sessions[session_id]
        stage_manager = session_data['stage_manager']
        stats = stage_manager.get_statistics()
        
        response = {
            'status': session_data['status'],
            'symbol': session_data['symbol'],
            'statistics': stats,
            'stage_history': stage_manager.get_stage_history()
        }
        
        return jsonify(response)
        
    except Exception as e:
        logger.error(f"Error fetching status: {e}", exc_info=True)
        return jsonify({'error': str(e)}), 500

@app.route('/update_capital/<session_id>', methods=['POST'])
def update_capital(session_id):
    """Обновление капитала."""
    try:
        if session_id not in sessions:
            return jsonify({'error': 'Session not found'}), 404
        
        data = request.get_json()
        new_capital = data.get('capital', 0)
        
        session_data = sessions[session_id]
        stage_manager = session_data['stage_manager']
        event = stage_manager.update_capital(new_capital)
        
        stats = stage_manager.get_statistics()
        
        return jsonify({
            'event': event,
            'statistics': stats
        })
        
    except Exception as e:
        logger.error(f"Error updating capital: {e}", exc_info=True)
        return jsonify({'error': str(e)}), 500

@app.route('/health', methods=['GET'])
def health():
    """Health check."""
    return jsonify({
        'status': 'ok',
        'bot': 'Safe Pump',
        'version': '1.0',
        'sessions_count': len(sessions)
    })

if __name__ == '__main__':
    logger.info("Starting Safe Pump Web App on port 5002...")
    app.run(host='0.0.0.0', port=5002, debug=False)

