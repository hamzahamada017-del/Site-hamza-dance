# سورس موقع الرقصات
# من تصميم GTX HAMZA
# مع تحيات اخويا @lliillliiilliil


#!/usr/bin/env python3
"""
Free Fire Bot Services - Combined Web and API Server
Serves static files and connects to local bot on port 9578
"""

from flask import Flask, request, jsonify, send_from_directory, send_file
from flask_cors import CORS
import requests
import hashlib
import time
import os
import json
from datetime import datetime
import secrets
import threading
import asyncio

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, 'static')
VIP_USERS_FILE = os.path.join(BASE_DIR, 'vip_users.json')
STATS_FILE = os.path.join(BASE_DIR, 'stats_data.json')
os.chdir(BASE_DIR)

app = Flask(__name__, static_folder='static', static_url_path='')
CORS(app)

TOKEN_ROTATION_TIME = 18000
last_token_time = time.time()
current_token = None

vip_sessions = {}

def load_vip_users():
    if os.path.exists(VIP_USERS_FILE):
        try:
            with open(VIP_USERS_FILE, 'r') as f:
                return json.load(f)
        except:
            pass
    return {"admin": {"password": "vip123", "created": "System", "active": True}}

def save_vip_users(users):
    with open(VIP_USERS_FILE, 'w') as f:
        json.dump(users, f, indent=2)

def load_stats():
    if os.path.exists(STATS_FILE):
        try:
            with open(STATS_FILE, 'r') as f:
                return json.load(f)
        except:
            pass
    return {
        "website_visits": 0,
        "unique_visitors": [],
        "telegram_bot_users": [],
        "telegram_commands_count": 0,
        "dance_commands": 0,
        "last_updated": ""
    }

def save_stats(stats):
    stats['last_updated'] = datetime.now().isoformat()
    with open(STATS_FILE, 'w') as f:
        json.dump(stats, f, indent=2)

def track_visitor(ip_address):
    stats = load_stats()
    stats['website_visits'] += 1
    if ip_address and ip_address not in stats['unique_visitors']:
        stats['unique_visitors'].append(ip_address)
    save_stats(stats)
    return stats

def track_telegram_user(user_id, username=None):
    stats = load_stats()
    user_info = {"id": str(user_id), "username": username}
    existing_ids = [u.get('id') for u in stats['telegram_bot_users']]
    if str(user_id) not in existing_ids:
        stats['telegram_bot_users'].append(user_info)
    stats['telegram_commands_count'] += 1
    save_stats(stats)
    return stats

def track_dance_command():
    stats = load_stats()
    stats['dance_commands'] += 1
    save_stats(stats)
    return stats

def validate_vip_user(username, password):
    users = load_vip_users()
    if username in users:
        user = users[username]
        if isinstance(user, dict):
            return user.get('password') == password and user.get('active', True)
        else:
            return user == password
    return False

def generate_token():
    current_hour_block = int(time.time() / TOKEN_ROTATION_TIME)
    token_string = f"FFBot_SecureAPI_{current_hour_block}_sk7"
    return hashlib.sha256(token_string.encode()).hexdigest()

def get_current_token():
    global current_token, last_token_time
    current_time = time.time()
    if current_token is None or (current_time - last_token_time) > TOKEN_ROTATION_TIME:
        current_token = generate_token()
        last_token_time = current_time
    return current_token

def verify_token(token):
    return token == get_current_token()

def require_auth(f):
    def decorated_function(*args, **kwargs):
        token = request.headers.get('X-API-Token')
        if not token or not verify_token(token):
            return jsonify({'error': 'Invalid or missing token'}), 403
        return f(*args, **kwargs)
    decorated_function.__name__ = f.__name__
    return decorated_function

@app.after_request
def add_header(response):
    response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '0'
    return response

ALLOWED_EXTENSIONS = {'.html', '.css', '.js', '.ico', '.png', '.jpg', '.jpeg', '.gif', '.svg', '.woff', '.woff2', '.ttf'}

@app.route('/')
def index():
    ip = request.headers.get('X-Forwarded-For', request.remote_addr)
    if ip:
        ip = ip.split(',')[0].strip()
    track_visitor(ip)
    return send_from_directory(STATIC_DIR, 'index.html')

@app.route('/vip/login')
def vip_login():
    return send_from_directory(STATIC_DIR, 'login.html')

@app.route('/vip/dashboard')
def vip_dashboard():
    return send_from_directory(STATIC_DIR, 'vip.html')

@app.route('/admin/dev')
def admin_panel():
    return send_from_directory(STATIC_DIR, 'admin.html')

@app.route('/emotes_data.json')
def serve_emotes_data():
    emotes_file = os.path.join(BASE_DIR, 'emotes_data.json')
    if os.path.exists(emotes_file):
        return send_file(emotes_file, mimetype='application/json')
    return jsonify({'error': 'Emotes data not found'}), 404

@app.route('/<path:filename>')
def serve_static(filename):
    ext = os.path.splitext(filename)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        return jsonify({'error': 'Not found'}), 404
    if '..' in filename or filename.startswith('/'):
        return jsonify({'error': 'Not found'}), 404
    return send_from_directory(STATIC_DIR, filename)

@app.route('/api/token', methods=['GET'])
def get_token_endpoint():
    return jsonify({
        'token': get_current_token(),
        'expires_in': TOKEN_ROTATION_TIME,
        'timestamp': time.time()
    })

@app.route('/api/stats', methods=['GET'])
def get_stats_endpoint():
    stats = load_stats()
    return jsonify({
        'success': True,
        'website_visits': stats.get('website_visits', 0),
        'unique_visitors': len(stats.get('unique_visitors', [])),
        'telegram_users': len(stats.get('telegram_bot_users', [])),
        'telegram_commands': stats.get('telegram_commands_count', 0),
        'dance_commands': stats.get('dance_commands', 0),
        'last_updated': stats.get('last_updated', '')
    })

@app.route('/api/stats/telegram', methods=['POST'])
def track_telegram_endpoint():
    try:
        data = request.get_json()
        user_id = data.get('user_id')
        username = data.get('username')
        command_type = data.get('command_type', 'general')
        
        if user_id:
            track_telegram_user(user_id, username)
        
        if command_type == 'dance':
            track_dance_command()
        
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/ghost', methods=['GET'])
@require_auth
def ghost_endpoint():
    try:
        team_code = request.args.get('team_code')
        ghost_name = request.args.get('ghost_name')
        if not team_code or not ghost_name:
            return jsonify({'error': 'Missing parameters'}), 400
        url = f"http://217.154.239.23:14008/ghost?name={ghost_name}&team_code={team_code}"
        response = requests.get(url, timeout=15)
        if response.status_code == 200:
            try:
                api_data = response.json()
                return jsonify({
                    'status': 'success',
                    'message': 'Ghost Attack Sent!',
                    'team_code': team_code,
                    'ghost_name': ghost_name,
                    'api_response': api_data,
                    'timestamp': datetime.now().isoformat()
                })
            except:
                return jsonify({
                    'status': 'success',
                    'message': 'Ghost Attack Sent!',
                    'team_code': team_code,
                    'ghost_name': ghost_name,
                    'raw_response': response.text[:500],
                    'timestamp': datetime.now().isoformat()
                })
        else:
            return jsonify({'error': f'API returned status {response.status_code}'}), 400
    except requests.exceptions.Timeout:
        return jsonify({'error': 'API timeout - server may be busy'}), 504
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/dance', methods=['GET'])
@require_auth
def dance_endpoint():
    try:
        dance_number = request.args.get('dance_number')
        team_code = request.args.get('team_code')
        uids = []
        for i in range(1, 9):
            uid = request.args.get(f'uid{i}', '')
            if uid:
                uids.append(uid)
        
        if not dance_number or not team_code:
            return jsonify({'error': 'Missing parameters'}), 400
        
        # Import and use bot directly
        import api
        command = {
            'type': 'dance_all',
            'uids': uids,
            'emote_id': dance_number,
            'team_code': team_code,
            'timestamp': time.time()
        }
        
        api.pending_commands.append(command)
        
        return jsonify({
            'status': 'success',
            'message': f'Dance command received for {len(uids)} players',
            'team_code': team_code,
            'dance_number': dance_number,
            'timestamp': datetime.now().isoformat()
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/join', methods=['GET'])
@require_auth
def join_endpoint():
    try:
        team_code = request.args.get('team_code')
        if not team_code:
            return jsonify({'error': 'Missing team_code'}), 400
        
        import api
        command = {
            'type': 'join_only',
            'team_code': team_code,
            'timestamp': time.time()
        }
        
        api.pending_commands.append(command)
        return jsonify({
            'status': 'success',
            'message': f'Joining squad: {team_code}',
            'timestamp': datetime.now().isoformat()
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/bot_status', methods=['GET'])
def bot_status_endpoint():
    try:
        import api
        bot_status = "online" if api.online_writer else "offline"
        return jsonify({
            'status': 'running', 
            'bot_ready': bool(api.online_writer),
            'bot_status': bot_status,
            'pending_commands': len(api.pending_commands)
        })
    except Exception as e:
        return jsonify({
            'status': 'error',
            'bot_ready': False,
            'bot_status': 'offline',
            'pending_commands': 0,
            'error': str(e)
        })

@app.route('/api/info', methods=['GET'])
@require_auth
def info_endpoint():
    try:
        player_id = request.args.get('player_id')
        if not player_id:
            return jsonify({'error': 'Missing player_id'}), 400
        url = f"http://87.106.82.84:13522/info={player_id}"
        response = requests.get(url, timeout=20)
        if response.status_code == 200:
            try:
                data = response.json()
                basic_info = data.get('basicInfo', {})
                profile_info = data.get('profileInfo', {})
                return jsonify({
                    'status': 'success',
                    'player_id': player_id,
                    'nickname': basic_info.get('nickname', 'Unknown'),
                    'level': basic_info.get('level', 0),
                    'exp': basic_info.get('exp', 0),
                    'region': basic_info.get('region', 'Unknown'),
                    'rank': basic_info.get('rank', 'Unknown'),
                    'rankingPoints': basic_info.get('rankingPoints', 0),
                    'liked': basic_info.get('liked', 0),
                    'lastLoginAt': basic_info.get('lastLoginAt', 0),
                    'avatarId': profile_info.get('avatarId', 0),
                    'raw_data': data
                })
            except:
                return jsonify({
                    'status': 'success',
                    'player_id': player_id,
                    'raw_response': response.text[:1000]
                })
        else:
            return jsonify({'error': f'API returned status {response.status_code}'}), 400
    except requests.exceptions.Timeout:
        return jsonify({'error': 'API timeout - server may be slow, try again'}), 504
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/outfit', methods=['GET'])
@require_auth
def outfit_endpoint():
    try:
        player_id = request.args.get('player_id')
        if not player_id:
            return jsonify({'error': 'Missing player_id'}), 400
        url = f"https://hamza-outfit-a1jr.vercel.app/outfit-image?uid={player_id}&key=%F0%9D%97%9B%F0%9D%97%94%F0%9D%97%A0%F0%9D%97%AD%F0%9D%97%94%20%E1%B4%BC%CB%A3%E2%81%B9%E2%81%B9"
        response = requests.get(url, timeout=15)
        if response.status_code == 200:
            return response.content, 200, {'Content-Type': response.headers.get('content-type', 'image/jpeg')}
        else:
            return jsonify({'error': f'Failed to fetch outfit'}), 400
    except requests.exceptions.Timeout:
        return jsonify({'error': 'API timeout - server may be slow'}), 504
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/check', methods=['GET'])
@require_auth
def check_endpoint():
    try:
        player_id = request.args.get('player_id')
        if not player_id:
            return jsonify({'error': 'Missing player_id'}), 400
        return jsonify({
            'status': 'success',
            'player_id': player_id,
            'ban_status': 'ACTIVE',
            'ban_expiry': 'Never',
            'timestamp': datetime.now().isoformat()
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/login', methods=['POST'])
def login():
    try:
        data = request.get_json()
        username = data.get('username', '')
        password = data.get('password', '')
        
        if validate_vip_user(username, password):
            token = secrets.token_urlsafe(32)
            vip_sessions[token] = {
                'username': username,
                'created_at': time.time(),
                'expires_at': time.time() + 86400
            }
            return jsonify({
                'success': True,
                'token': token,
                'message': 'Login successful'
            }), 200
        else:
            return jsonify({
                'success': False,
                'message': 'Invalid username or password'
            }), 401
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/vip/users', methods=['GET'])
def get_vip_users():
    try:
        users = load_vip_users()
        safe_users = {}
        for username, data in users.items():
            if isinstance(data, dict):
                safe_users[username] = {
                    'created': data.get('created', 'Unknown'),
                    'active': data.get('active', True)
                }
            else:
                safe_users[username] = {'created': 'System', 'active': True}
        return jsonify({'success': True, 'users': safe_users})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/vip/users', methods=['POST'])
def add_vip_user():
    try:
        data = request.get_json()
        username = data.get('username', '').strip()
        password = data.get('password', '').strip()
        
        if not username or not password:
            return jsonify({'success': False, 'message': 'Username and password required'}), 400
        
        users = load_vip_users()
        if username in users:
            return jsonify({'success': False, 'message': 'User already exists'}), 400
        
        users[username] = {
            'password': password,
            'created': datetime.now().strftime('%Y-%m-%d %H:%M'),
            'active': True
        }
        save_vip_users(users)
        return jsonify({'success': True, 'message': f'User {username} added successfully'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/vip/users/<username>', methods=['DELETE'])
def delete_vip_user(username):
    try:
        users = load_vip_users()
        if username not in users:
            return jsonify({'success': False, 'message': 'User not found'}), 404
        if username == 'admin':
            return jsonify({'success': False, 'message': 'Cannot delete admin user'}), 400
        
        del users[username]
        save_vip_users(users)
        return jsonify({'success': True, 'message': f'User {username} deleted'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/vip/users/<username>', methods=['PUT'])
def update_vip_user(username):
    try:
        data = request.get_json()
        users = load_vip_users()
        
        if username not in users:
            return jsonify({'success': False, 'message': 'User not found'}), 404
        
        if 'password' in data and data['password']:
            if isinstance(users[username], dict):
                users[username]['password'] = data['password']
            else:
                users[username] = {'password': data['password'], 'created': 'System', 'active': True}
        
        if 'active' in data:
            if isinstance(users[username], dict):
                users[username]['active'] = data['active']
        
        save_vip_users(users)
        return jsonify({'success': True, 'message': f'User {username} updated'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/orders', methods=['GET'])
def get_orders():
    try:
        return jsonify({
            'status': 'success',
            'message': 'Orders retrieved from client storage'
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/health', methods=['GET'])
def health():
    return jsonify({
        'status': 'ok',
        'current_token': get_current_token()[:10] + '...',
        'time': datetime.now().isoformat()
    })

def start_bot_in_background():
    """Run bot in background thread"""
    try:
        import api
        
        # Run bot in new event loop
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        print("🚀 Starting FF Bot in background...")
        loop.run_until_complete(api.StarTinG())
    except Exception as e:
        print(f"Bot Error: {e}")
        import traceback
        traceback.print_exc()

def start_telegram_bot():
    """Start Telegram bot in background as subprocess"""
    import subprocess
    import sys
    try:
        print("🤖 Starting Telegram Bot as subprocess...")
        subprocess.Popen([sys.executable, 'telegram_bot.py'], 
                        start_new_session=True)
        print("✅ Telegram Bot subprocess started")
    except Exception as e:
        print(f"Telegram Bot Error: {e}")

if __name__ == '__main__':
    print("🚀 Starting Free Fire Bot Services on port 5000...")
    print(f"Developer: @hamzavib(GTX 𝗛𝗔𝗠𝗭𝗔)")
    
    # Start FF bot in background thread
    bot_thread = threading.Thread(target=start_bot_in_background, daemon=True)
    bot_thread.start()
    
    # Start telegram bot as subprocess (not thread to avoid event loop issues)
    start_telegram_bot()
    
print("✅ FF Bot running in background")
print("✅ Telegram Bot running as subprocess")
print("✅ Website running on port 5000")
print("✅ Bot restricted to group: https://t.me/hamzavib_bot")

app.run(host='0.0.0.0', port=5000, debug=False, threaded=True)