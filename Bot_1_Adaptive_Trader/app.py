# app.py - ADAPTIVE TRADER WEB APP (Port: 5001)
from flask import Flask, render_template, jsonify, request
from flask_cors import CORS
import threading
import uuid
import time
import logging
import pandas as pd
import numpy as np
from optimizer import run_adaptive_optimization, run_quick_optimization
from coin_scanner import CoinScanner
from data_loader import check_coin_age, get_suitable_timeframes

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('adaptive_bot.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

app = Flask(__name__)
CORS(app)

# Список таймфреймов
TIMEFRAMES = ['3m', '5m', '15m', '30m', '1h', '4h']

# Хранилище сессий
optimization_sessions = {}

# Сканер монет
coin_scanner = CoinScanner()

def make_json_serializable(obj):
    """Конвертирует объекты в JSON-сериализуемый формат."""
    if obj is None or obj is pd.NaT:
        return None
    if isinstance(obj, float) and np.isnan(obj):
        return None
    if isinstance(obj, pd.Timestamp):
        return obj.isoformat()
    if isinstance(obj, pd.DataFrame):
        df_copy = obj.copy()
        if isinstance(df_copy.index, pd.DatetimeIndex):
            df_copy.index = df_copy.index.astype(str)
        result = df_copy.to_dict()
        return make_json_serializable(result)
    elif isinstance(obj, pd.Series):
        series_copy = obj.copy()
        if isinstance(series_copy.index, pd.DatetimeIndex):
            series_copy.index = series_copy.index.astype(str)
        result = series_copy.to_dict()
        return make_json_serializable(result)
    elif isinstance(obj, dict):
        return {
            str(key) if isinstance(key, pd.Timestamp) else make_json_serializable(key): 
            make_json_serializable(value) 
            for key, value in obj.items()
        }
    elif isinstance(obj, (list, tuple)):
        return [make_json_serializable(item) for item in obj]
    elif isinstance(obj, pd.Timedelta):
        return str(obj)
    elif isinstance(obj, (np.integer, np.floating)):
        return obj.item()
    elif isinstance(obj, (np.ndarray,)):
        return obj.tolist()
    else:
        return obj

def run_optimization_thread(session_id, symbol, optimization_type, mode, market_type, initial_capital):
    """Запускает оптимизацию в отдельном потоке."""
    try:
        session_data = optimization_sessions[session_id]
        session_data['status'] = 'running'
        session_data['start_time'] = time.time()
        session_data['results'] = {}
        
        logger.info(f"Starting optimization: {symbol}, mode: {mode}, market: {market_type}, capital: ${initial_capital}")
        
        # Проверяем историю монеты
        is_valid, coin_age_days = check_coin_age(symbol, min_days=1)
        if not is_valid:
            session_data['status'] = 'error'
            session_data['error'] = f"Insufficient history: {coin_age_days} days"
            return
        
        # Получаем подходящие таймфреймы
        suitable_timeframes = get_suitable_timeframes(coin_age_days)
        if not suitable_timeframes:
            session_data['status'] = 'error'
            session_data['error'] = f"No suitable timeframes for {coin_age_days} days history"
            return
        
        session_data['coin_age_days'] = coin_age_days
        session_data['suitable_timeframes'] = suitable_timeframes
        
        total_tf = len(suitable_timeframes)
        completed = 0
        
        for timeframe in suitable_timeframes:
            logger.info(f"Optimizing {symbol} on {timeframe} (mode: {mode})")
            
            session_data['progress'] = {
                'current_timeframe': timeframe,
                'completed_timeframes': completed,
                'total_timeframes': total_tf,
                'progress_percent': int((completed / total_tf) * 100),
                'mode': mode
            }
            
            if optimization_type == 'quick':
                stats, params = run_quick_optimization(symbol, timeframe, mode, initial_capital)
            else:
                stats, params = run_adaptive_optimization(symbol, timeframe, mode, initial_capital)
            
            if stats is not None and params is not None:
                session_data['results'][timeframe] = {
                    'stats': stats,
                    'params': params
                }
                logger.info(f"Completed {symbol} on {timeframe}")
            else:
                logger.error(f"Failed {symbol} on {timeframe}")
                session_data['results'][timeframe] = None
            
            completed += 1
        
        # Определяем лучший результат
        best_tf = None
        best_return = -float('inf')
        for tf, result in session_data['results'].items():
            if result and result['stats'].get('Return [%]', -float('inf')) > best_return:
                best_return = result['stats']['Return [%]']
                best_tf = tf
        
        session_data['best_timeframe'] = best_tf
        session_data['best_result'] = session_data['results'].get(best_tf) if best_tf else None
        session_data['status'] = 'completed'
        session_data['end_time'] = time.time()
        session_data['progress'] = {
            'current_timeframe': 'Completed',
            'completed_timeframes': total_tf,
            'total_timeframes': total_tf,
            'progress_percent': 100
        }
        
        logger.info(f"Optimization completed for session {session_id}")
        
    except Exception as e:
        logger.error(f"Optimization thread error for session {session_id}: {e}", exc_info=True)
        optimization_sessions[session_id]['status'] = 'error'
        optimization_sessions[session_id]['error'] = str(e)

@app.route('/')
def index():
    """Главная страница."""
    return render_template('index.html', timeframes=TIMEFRAMES)

@app.route('/start_optimization', methods=['POST'])
def start_optimization():
    """Запуск оптимизации."""
    try:
        data = request.get_json()
        symbol = data.get('symbol', '').upper()
        optimization_type = data.get('optimization_type', 'quick')
        mode = data.get('mode', 'balanced')
        market_type = data.get('market_type', 'spot')
        initial_capital = data.get('initial_capital', 100.0)
        
        if not symbol:
            return jsonify({'error': 'Symbol is required'}), 400
        
        session_id = str(uuid.uuid4())
        optimization_sessions[session_id] = {
            'symbol': symbol,
            'status': 'initializing',
            'progress': {},
            'results': {},
            'mode': mode,
            'market_type': market_type,
            'initial_capital': initial_capital
        }
        
        # Запускаем в отдельном потоке
        thread = threading.Thread(
            target=run_optimization_thread,
            args=(session_id, symbol, optimization_type, mode, market_type, initial_capital)
        )
        thread.daemon = True
        thread.start()
        
        logger.info(f"Optimization started: session={session_id}, symbol={symbol}")
        return jsonify({'session_id': session_id})
        
    except Exception as e:
        logger.error(f"Error starting optimization: {e}", exc_info=True)
        return jsonify({'error': str(e)}), 500

@app.route('/optimization_status/<session_id>', methods=['GET'])
def optimization_status(session_id):
    """Статус оптимизации."""
    try:
        if session_id not in optimization_sessions:
            return jsonify({'error': 'Session not found'}), 404
        
        session_data = optimization_sessions[session_id]
        response = {
            'status': session_data['status'],
            'symbol': session_data['symbol'],
            'progress': session_data.get('progress', {}),
            'mode': session_data.get('mode', 'balanced')
        }
        
        if session_data['status'] == 'completed':
            response['coin_age_days'] = session_data.get('coin_age_days', 0)
            response['suitable_timeframes'] = session_data.get('suitable_timeframes', [])
            response['best_timeframe'] = session_data.get('best_timeframe')
            response['best_result'] = make_json_serializable(session_data.get('best_result'))
            response['results'] = make_json_serializable(session_data.get('results', {}))
            elapsed = session_data.get('end_time', 0) - session_data.get('start_time', 0)
            response['elapsed_time'] = round(elapsed, 2)
        
        if session_data['status'] == 'error':
            response['error'] = session_data.get('error', 'Unknown error')
        
        return jsonify(response)
        
    except Exception as e:
        logger.error(f"Error fetching status for {session_id}: {e}", exc_info=True)
        return jsonify({'error': str(e)}), 500

@app.route('/api/get_all_symbols', methods=['GET'])
def get_all_symbols():
    """Получение списка всех символов."""
    try:
        market_type = request.args.get('market_type', 'spot')
        symbols = coin_scanner.get_all_symbols(market_type)
        return jsonify({'symbols': symbols})
    except Exception as e:
        logger.error(f"Error fetching symbols: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/scan_coins', methods=['POST'])
def scan_coins():
    """Сканирование монет."""
    try:
        data = request.get_json()
        scan_type = data.get('scan_type', 'high_activity')
        market_type = data.get('market_type', 'spot')
        limit = data.get('limit', 50)
        
        results = coin_scanner.scan_coins(scan_type, market_type, limit)
        
        return jsonify({
            'coins': results,
            'count': len(results)
        })
    except Exception as e:
        logger.error(f"Scan error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/health', methods=['GET'])
def health():
    """Health check."""
    return jsonify({
        'status': 'ok',
        'bot': 'Adaptive Trader',
        'version': '1.0',
        'sessions_count': len(optimization_sessions)
    })

if __name__ == '__main__':
    logger.info("Starting Adaptive Trader Web App on port 5001...")
    app.run(host='0.0.0.0', port=5001, debug=False)

