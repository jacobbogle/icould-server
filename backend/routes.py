import os
from flask import Response, render_template, request, session, redirect, url_for, flash
import icloud_service
from icloud_service import api, files_audiobooks, files_music, files_ebooks, files_documents, user_files, refresh_files, extensions_audiobooks, extensions_music, extensions_ebooks, extensions_documents, extensions, directory, authenticate as icloud_authenticate, authenticated as icloud_authenticated, requires_2fa as icloud_requires_2fa, save_credentials, load_credentials, is_registered
from auth import create_user, delete_user, get_all_users, create_kid, delete_kid, get_kids_for_user, create_teen, delete_teen, get_teens_for_user, get_user_type, change_kid_password, change_teen_password, change_user_password, get_organized_users

def index():
    username = session.get('username')
    
    users_list = get_all_users()
    kids_list = get_kids_for_user(username) if username else []
    teens_list = get_teens_for_user(username) if username else []
    user_type = get_user_type(username) if username else 'unknown'
    organized_users = get_organized_users()
    
    # Determine which users' files this user can see
    visible_users = []
    if username == 'admin':
        # Admin sees all users
        visible_users = list(user_files.keys())
    elif user_type == 'parent':
        # Parent sees themselves, their kids, and their teens
        visible_users = [username]
        visible_users.extend([kid['username'] for kid in kids_list])
        visible_users.extend([teen['username'] for teen in teens_list])
    else:
        # Single users and others see only themselves
        visible_users = [username] if username else []
    
    # Organize files by user for the visible users
    user_audiobooks = {}
    user_music = {}
    user_ebooks = {}
    user_documents = {}
    
    print(f"DEBUG: Visible users: {visible_users}")
    print(f"DEBUG: Available user_files: {list(user_files.keys())}")
    
    for user in visible_users:
        if user in user_files:
            user_audiobooks[user] = list(user_files[user]['audiobooks'].keys())
            user_music[user] = list(user_files[user]['music'].keys())
            user_ebooks[user] = list(user_files[user]['ebooks'].keys())
            user_documents[user] = list(user_files[user]['documents'].keys())
            print(f"DEBUG: User {user} audiobooks: {user_audiobooks[user]}")
        else:
            print(f"DEBUG: User {user} not found in user_files")
    
    print(f"DEBUG: Final audiobooks data: {user_audiobooks}")
    
    return render_template('index.html', 
                           audiobooks=user_audiobooks, 
                           music=user_music, 
                           ebooks=user_ebooks, 
                           documents=user_documents, 
                           directory=directory, 
                           username=username, 
                           icloud_authenticated=icloud_authenticated, 
                           is_registered=is_registered(), 
                           users=users_list,
                           organized_users=organized_users,
                           kids=kids_list,
                           teens=teens_list,
                           user_type=user_type)

def download(filename):
    # First check if we have a real object in the global files dictionary
    if filename in icloud_service.files and not isinstance(icloud_service.files[filename], str):
        node = icloud_service.files[filename]
        response = node.open()
        return Response(response.content, mimetype=response.headers.get('Content-Type', 'application/octet-stream'), headers={"Content-Disposition": f"attachment; filename={filename}"})

    # If not, check user_files and refresh if needed
    for user, media_data in user_files.items():
        for media_type, files_dict in media_data.items():
            for path, node in files_dict.items():
                if path.endswith('/' + filename) or path == filename:
                    # Check if this is a dummy object from saved data
                    if isinstance(node, str) and node.startswith('dummy_object_for_'):
                        # Need to refresh files to get real objects
                        refresh_files()
                        # After refresh, check the global files dictionary
                        if filename in icloud_service.files and not isinstance(icloud_service.files[filename], str):
                            node = icloud_service.files[filename]
                            response = node.open()
                            return Response(response.content, mimetype=response.headers.get('Content-Type', 'application/octet-stream'), headers={"Content-Disposition": f"attachment; filename={filename}"})
                        else:
                            return "File temporarily unavailable, please try again", 503
                    else:
                        # We have a real object
                        response = node.open()
                        return Response(response.content, mimetype=response.headers.get('Content-Type', 'application/octet-stream'), headers={"Content-Disposition": f"attachment; filename={filename}"})

    return "File not found", 404

def sync(local_dir=None):
    return "Sync functionality is not available in the simplified version. Only main folder creation is supported.", 400

def sync_status():
    """Get current sync status"""
    from websocket_service import get_sync_status
    return get_sync_status()

def icloud_login():
    if session.get('username') != 'admin':
        return "Access denied", 403
    creds = load_credentials()
    has_creds = bool(creds.get('apple_id') and creds.get('apple_password'))
    if request.method == 'POST':
        if 'apple_id' in request.form:
            # Setting credentials
            apple_id = request.form['apple_id']
            apple_password = request.form['apple_password']
            save_credentials(apple_id, apple_password)
            # Try to authenticate
            result = icloud_authenticate()
            if result == '2fa_required':
                return render_template('icloud_login.html', requires_2fa=True, has_creds=True, error=None)
            elif result:
                # Authentication successful - create iCloud folders
                _create_icloud_folders_on_registration()
                return redirect(url_for('index'))
            else:
                return render_template('icloud_login.html', has_creds=True, error="Authentication failed")
        else:
            # Submitting 2FA code
            twofa_code = request.form.get('twofa_code')
            result = icloud_authenticate(twofa_code)
            if result:
                # 2FA successful - create iCloud folders
                _create_icloud_folders_on_registration()
                return redirect(url_for('index'))
            else:
                return render_template('icloud_login.html', requires_2fa=True, has_creds=True, error="Invalid 2FA code")
    if icloud_authenticated:
        return render_template('icloud_login.html', authenticated=True, has_creds=True)
    elif icloud_requires_2fa:
        return render_template('icloud_login.html', requires_2fa=True, has_creds=True)
    elif has_creds:
        return render_template('icloud_login.html', has_creds=True, retry=True)
    else:
        return render_template('icloud_login.html', has_creds=False)

def favicon():
    """Serve favicon.ico - return 204 No Content to prevent 404 errors"""
    return Response(status=204)


def _create_icloud_folders_on_registration():
    """
    Create iCloud folders when iCloud account is successfully registered/authenticated.
    This ensures the host account has its iCloud folder structure.
    """
    try:
        from host_account_setup import setup_host_cloud_folders_three_phase_async
        import asyncio
        
        print("Creating iCloud folders for host account after registration...")
        asyncio.run(setup_host_cloud_folders_three_phase_async())
        print("iCloud folders created successfully after registration")
        
    except Exception as e:
        print(f"Warning: Could not create iCloud folders after registration: {e}")
        # Don't fail the registration if folder creation fails

def api_create_user():
    """API endpoint for creating users (fallback for WebSocket)"""
    from flask import jsonify
    from auth import create_user
    from host_account_setup import setup_user_folders
    import asyncio
    
    if request.method != 'POST':
        return jsonify({'success': False, 'message': 'Method not allowed'}), 405
    
    data = request.get_json()
    if not data:
        return jsonify({'success': False, 'message': 'No data provided'}), 400
    
    username = data.get('username')
    password = data.get('password')
    confirm_password = data.get('confirm_password')
    user_type = data.get('user_type', 'single')
    create_local_folders = data.get('create_local_folders', True)
    create_icloud_folders = data.get('create_icloud_folders', False)
    
    # Create the user account
    success, message = create_user(username, password, confirm_password, user_type)
    
    if success:
        # Create folders if requested using async phased method
        try:
            if create_local_folders or create_icloud_folders:
                folder_success, folder_message = setup_user_folders(
                    username, 
                    create_local=create_local_folders, 
                    create_icloud=create_icloud_folders
                )
                if folder_message:
                    message += f" | {folder_message}"
        except Exception as e:
            message += f" | Folder creation failed: {str(e)}"
    
    return jsonify({'success': success, 'message': message})


def api_create_kid():
    """API endpoint for creating kid accounts (fallback for WebSocket)"""
    from flask import jsonify
    from auth import create_kid
    
    if request.method != 'POST':
        return jsonify({'success': False, 'message': 'Method not allowed'}), 405
    
    data = request.get_json()
    if not data:
        return jsonify({'success': False, 'message': 'No data provided'}), 400
    
    parent_username = data.get('parent_username')
    kid_username = data.get('kid_username')
    password = data.get('password')
    confirm_password = data.get('confirm_password')
    
    # Create the kid account (kids don't get their own folders)
    success, message = create_kid(parent_username, kid_username, password, confirm_password)
    
    return jsonify({'success': success, 'message': message})


def api_create_teen():
    """API endpoint for creating teen accounts (fallback for WebSocket)"""
    from flask import jsonify
    from auth import create_teen
    
    if request.method != 'POST':
        return jsonify({'success': False, 'message': 'Method not allowed'}), 405
    
    data = request.get_json()
    if not data:
        return jsonify({'success': False, 'message': 'No data provided'}), 400
    
    parent_username = data.get('parent_username')
    teen_username = data.get('teen_username')
    password = data.get('password')
    confirm_password = data.get('confirm_password')
    
    # Create the teen account (teens don't get their own folders)
    success, message = create_teen(parent_username, teen_username, password, confirm_password)
    
    return jsonify({'success': success, 'message': message})