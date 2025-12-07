import threading
import time
from flask_socketio import SocketIO, emit
from icloud_service import refresh_files, authenticated, api, folder
import json

socketio = None
refresh_thread = None
stop_refresh = False
connected_clients = 0

def init_socketio(app):
    """Initialize SocketIO with the Flask app"""
    global socketio
    socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

    @socketio.on('connect')
    def handle_connect():
        global connected_clients
        connected_clients += 1
        print(f"Client connected. Total clients: {connected_clients}")
        emit('status', {'message': 'Connected to iCloud sync service'})

    @socketio.on('disconnect')
    def handle_disconnect():
        global connected_clients
        connected_clients -= 1
        print(f"Client disconnected. Total clients: {connected_clients}")

    @socketio.on('request_sync')
    def handle_sync_request(data=None):
        """Handle manual sync request from client"""
        if not authenticated:
            emit('sync_error', {'message': 'iCloud not authenticated'})
            return

        emit('sync_started', {'message': 'Starting iCloud sync...'})
        success = perform_sync()
        if success:
            emit('sync_completed', {'message': 'Sync completed successfully'})
        else:
            emit('sync_error', {'message': 'Sync failed'})

    @socketio.on('start_auto_sync')
    def handle_start_auto_sync():
        """Start automatic sync for this client"""
        start_auto_sync()

    @socketio.on('stop_auto_sync')
    def handle_stop_auto_sync():
        """Stop automatic sync for this client"""
        stop_auto_sync()

    @socketio.on('create_user')
    def handle_create_user(data):
        """Handle user creation via WebSocket"""
        try:
            print(f"DEBUG: WebSocket create_user handler called with data: {data}")
            from auth import create_user
            from host_account_setup import setup_user_folders
            
            username = data.get('username')
            password = data.get('password')
            confirm_password = data.get('confirm_password')
            user_type = data.get('user_type', 'single')  # Default to 'single' instead of 'user'
            create_local_folders = data.get('create_local_folders', True)
            create_icloud_folders = data.get('create_icloud_folders', False)
            
            print(f"DEBUG: Creating user {username} with type {user_type}")
            
            # Create the user account
            success, message = create_user(username, password, confirm_password, user_type)
            
            print(f"DEBUG: User creation result: success={success}, message={message}")
            
            if success:
                # Create folders if requested using async phased method
                folder_success = True
                folder_message = ""
                
                try:
                    if create_local_folders or create_icloud_folders:
                        print(f"DEBUG: Creating folders for {username}")
                        folder_success, folder_message = setup_user_folders(
                            username, 
                            create_local=create_local_folders, 
                            create_icloud=create_icloud_folders
                        )
                        print(f"DEBUG: Folder creation result: {folder_message}")
                except Exception as e:
                    print(f"DEBUG: Folder creation exception: {e}")
                    folder_success = False
                    folder_message = f"Folder creation failed: {str(e)}"
                
                # Combine messages
                if folder_message:
                    message += f" | {folder_message}"
            
            print(f"DEBUG: Emitting operation_result: success={success}, message={message}")
            emit('operation_result', {'action': 'create_user', 'success': success, 'message': message})
            
        except Exception as e:
            print(f"DEBUG: WebSocket handler exception: {e}")
            import traceback
            traceback.print_exc()
            emit('operation_result', {'action': 'create_user', 'success': False, 'message': f'Handler error: {str(e)}'})

    @socketio.on('delete_user')
    def handle_delete_user(data):
        """Handle user deletion via WebSocket"""
        from auth import delete_user
        username = data.get('username')
        success = delete_user(username)
        message = "User deleted successfully" if success else "Failed to delete user"
        emit('operation_result', {'action': 'delete_user', 'success': success, 'message': message})

    @socketio.on('create_kid')
    def handle_create_kid(data):
        """Handle kid creation via WebSocket"""
        from auth import create_kid
        
        parent_username = data.get('parent_username')
        kid_username = data.get('kid_username')
        password = data.get('password')
        confirm_password = data.get('confirm_password')
        
        # Create the kid account (kids don't get their own folders)
        success, message = create_kid(parent_username, kid_username, password, confirm_password)
        
        emit('operation_result', {'action': 'create_kid', 'success': success, 'message': message})

    @socketio.on('delete_kid')
    def handle_delete_kid(data):
        """Handle kid deletion via WebSocket"""
        from auth import delete_kid
        from flask import session
        username = session.get('username', 'anonymous')
        kid_username = data.get('kid_username')
        success = delete_kid(username, kid_username)
        message = "Kid deleted successfully" if success else "Failed to delete kid"
        emit('operation_result', {'action': 'delete_kid', 'success': success, 'message': message})

    @socketio.on('create_teen')
    def handle_create_teen(data):
        """Handle teen creation via WebSocket"""
        from auth import create_teen
        
        parent_username = data.get('parent_username')
        teen_username = data.get('teen_username')
        password = data.get('password')
        confirm_password = data.get('confirm_password')
        
        # Create the teen account (teens don't get their own folders)
        success, message = create_teen(parent_username, teen_username, password, confirm_password)
        
        emit('operation_result', {'action': 'create_teen', 'success': success, 'message': message})

    @socketio.on('delete_teen')
    def handle_delete_teen(data):
        """Handle teen deletion via WebSocket"""
        from auth import delete_teen
        from flask import session
        username = session.get('username', 'anonymous')
        teen_username = data.get('teen_username')
        success = delete_teen(username, teen_username)
        message = "Teen deleted successfully" if success else "Failed to delete teen"
        emit('operation_result', {'action': 'delete_teen', 'success': success, 'message': message})

    @socketio.on('change_user_password')
    def handle_change_user_password(data):
        """Handle user password change via WebSocket"""
        from auth import change_user_password
        from flask import session
        username = session.get('username', 'anonymous')
        target_username = data.get('target_username')
        new_password = data.get('new_password')
        confirm_password = data.get('confirm_password')
        success, message = change_user_password(username, target_username, new_password, confirm_password)
        emit('operation_result', {'action': 'change_user_password', 'success': success, 'message': message})

    @socketio.on('change_kid_password')
    def handle_change_kid_password(data):
        """Handle kid password change via WebSocket"""
        from auth import change_kid_password
        from flask import session
        username = session.get('username', 'anonymous')
        kid_username = data.get('kid_username')
        new_password = data.get('new_password')
        confirm_password = data.get('confirm_password')
        success, message = change_kid_password(username, kid_username, new_password, confirm_password)
        emit('operation_result', {'action': 'change_kid_password', 'success': success, 'message': message})

    @socketio.on('change_teen_password')
    def handle_change_teen_password(data):
        """Handle teen password change via WebSocket"""
        from auth import change_teen_password
        from flask import session
        username = session.get('username', 'anonymous')
        teen_username = data.get('teen_username')
        new_password = data.get('new_password')
        confirm_password = data.get('confirm_password')
        success, message = change_teen_password(username, teen_username, new_password, confirm_password)
        emit('operation_result', {'action': 'change_teen_password', 'success': success, 'message': message})

    @socketio.on('change_current_user_password')
    def handle_change_current_user_password(data):
        """Handle current user password change via WebSocket"""
        from auth import change_current_user_password
        from flask import session
        username = session.get('username', 'anonymous')
        current_password = data.get('current_password')
        new_password = data.get('new_password')
        confirm_password = data.get('confirm_password')
        success, message = change_current_user_password(username, current_password, new_password, confirm_password)
        emit('operation_result', {'action': 'change_current_user_password', 'success': success, 'message': message})

    return socketio

def perform_sync():
    """Perform a sync operation and notify all clients"""
    try:
        print("Starting WebSocket-triggered sync...")
        old_file_count = len(get_current_file_count())

        refresh_files()

        new_file_count = len(get_current_file_count())
        files_added = new_file_count - old_file_count

        # Notify all clients of sync completion
        socketio.emit('sync_completed', {
            'message': f'Sync completed. {files_added} new files found.',
            'files_added': files_added,
            'total_files': new_file_count
        })

        print(f"Sync completed. Files added: {files_added}")
        return True

    except Exception as e:
        error_msg = f"Sync failed: {str(e)}"
        print(error_msg)
        socketio.emit('sync_error', {'message': error_msg})
        return False

def get_current_file_count():
    """Get current total file count across all categories"""
    from icloud_service import files_audiobooks, files_music, files_ebooks, files_documents
    return (list(files_audiobooks.keys()) +
            list(files_music.keys()) +
            list(files_ebooks.keys()) +
            list(files_documents.keys()))

def start_auto_sync(interval_seconds=300):
    """Start automatic sync in background thread"""
    global refresh_thread, stop_refresh

    if refresh_thread and refresh_thread.is_alive():
        print("Auto sync already running")
        return

    stop_refresh = False

    def auto_sync_worker():
        print(f"Starting auto sync with {interval_seconds}s interval")
        socketio.emit('auto_sync_started', {'interval': interval_seconds})

        while not stop_refresh:
            try:
                time.sleep(interval_seconds)
                if not stop_refresh and authenticated:
                    print("Performing scheduled sync...")
                    perform_sync()
            except Exception as e:
                print(f"Auto sync error: {e}")
                time.sleep(60)  # Wait a bit before retrying

        print("Auto sync stopped")

    refresh_thread = threading.Thread(target=auto_sync_worker, daemon=True)
    refresh_thread.start()

def stop_auto_sync():
    """Stop automatic sync"""
    global stop_refresh
    stop_refresh = True
    socketio.emit('auto_sync_stopped', {'message': 'Automatic sync stopped'})
    print("Auto sync stop requested")

def notify_file_change(filename, action="added"):
    """Notify clients when a file is added/changed/deleted"""
    if socketio:
        socketio.emit('file_change', {
            'filename': filename,
            'action': action,
            'timestamp': time.time()
        })

def get_sync_status():
    """Get current sync status for clients"""
    return {
        'authenticated': authenticated,
        'auto_sync_running': refresh_thread and refresh_thread.is_alive() if refresh_thread else False,
        'connected_clients': connected_clients,
        'total_files': len(get_current_file_count())
    }