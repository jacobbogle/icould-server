import sys
import os
sys.path.insert(0, 'backend')

from flask import Flask
from config import SECRET_KEY
from auth import login_required, login, logout, change_password
from routes import index, download, sync, icloud_login, favicon, api_create_user, api_create_kid, api_create_teen
from websocket_service import init_socketio
from host_account_setup import setup_host_account, is_first_install

app = Flask(__name__, template_folder='frontend/templates', static_folder='frontend/static')
app.secret_key = SECRET_KEY

# Set up the default host account only on first install in production (not during testing)
if os.getenv('FLASK_ENV') == 'production' and is_first_install() and not app.config.get('TESTING', False):
    with app.app_context():
        setup_host_account()

# Initialize SocketIO
socketio = init_socketio(app)

app.add_url_rule('/login', 'login', login, methods=['GET', 'POST'])
app.add_url_rule('/logout', 'logout', logout)
app.add_url_rule('/change_password', 'change_password', change_password, methods=['GET', 'POST'])
app.add_url_rule('/icloud_login', 'icloud_login', login_required(icloud_login), methods=['GET', 'POST'])
app.add_url_rule('/', 'index', login_required(index), methods=['GET', 'POST'])
app.add_url_rule('/download/<filename>', 'download', login_required(download))
app.add_url_rule('/sync/<path:local_dir>', 'sync', login_required(sync))
app.add_url_rule('/api/create_user', 'api_create_user', login_required(api_create_user), methods=['POST'])
app.add_url_rule('/api/create_kid', 'api_create_kid', login_required(api_create_kid), methods=['POST'])
app.add_url_rule('/api/create_teen', 'api_create_teen', login_required(api_create_teen), methods=['POST'])

if __name__ == '__main__':
    socketio.run(app, host='0.0.0.0', port=5000, debug=True)