from flask import session, redirect, url_for, request, render_template
import os
import json
import hashlib

USERS_FILE = os.path.join(os.path.dirname(__file__), 'users.json')

def load_users():
    if os.path.exists(USERS_FILE):
        with open(USERS_FILE, 'r') as f:
            users = json.load(f)
            if not users:
                users = {
                    'admin': {'password': hash_password('password'), 'type': 'admin'}
                }
                save_users(users)
            # Migrate old format if needed
            if 'admin' in users and isinstance(users['admin'], str):
                users = {k: {'password': v, 'type': 'admin' if k == 'admin' else 'user'} for k, v in users.items()}
                save_users(users)
            return users
    users = {
        'admin': {'password': hash_password('password'), 'type': 'admin'}
    }
    save_users(users)
    return users

def save_users(users):
    with open(USERS_FILE, 'w') as f:
        json.dump(users, f)

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def get_admin_password():
    users = load_users()
    return users.get('admin', {}).get('password', 'password')

def set_admin_password(new_password):
    users = load_users()
    users['admin']['password'] = hash_password(new_password)
    save_users(users)

def login_required(f):
    def wrapper(*args, **kwargs):
        if not session.get('username'):
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    wrapper.__name__ = f.__name__
    return wrapper

TEENS_FILE = os.path.join(os.path.dirname(__file__), 'teens.json')

def load_teens():
    if os.path.exists(TEENS_FILE):
        with open(TEENS_FILE, 'r') as f:
            return json.load(f)
    return {}

def save_teens(teens):
    with open(TEENS_FILE, 'w') as f:
        json.dump(teens, f)

def _username_exists_anywhere(username):
    """Check if a username exists anywhere (regular users, kids, or teens)"""
    # Check regular users
    users = load_users()
    if username in users:
        return True
    
    # Check kids
    kids = load_kids()
    for parent_kids in kids.values():
        if username in parent_kids:
            return True
    
    # Check teens
    teens = load_teens()
    for parent_teens in teens.values():
        if username in parent_teens:
            return True
    
    return False

def create_teen(parent_username, teen_username, password, confirm_password=None):
    # Validate username format - only letters and numbers, no spaces
    import re
    if not re.match(r'^[a-zA-Z0-9]+$', teen_username):
        return False, "Username must contain only letters and numbers, no spaces or special characters"
    
    if confirm_password is not None and password != confirm_password:
        return False, "Passwords do not match"
    
    # Check for username uniqueness across all user types
    if _username_exists_anywhere(teen_username):
        return False, "Username already exists"
    
    kids = load_kids()
    teens = load_teens()
    
    # Check total family accounts limit (10)
    current_kids = len(kids.get(parent_username, {}))
    current_teens = len(teens.get(parent_username, {}))
    if current_kids + current_teens >= 10:
        return False, "Maximum 10 family accounts allowed per parent"
    
    if parent_username not in teens:
        teens[parent_username] = {}
    teens[parent_username][teen_username] = hash_password(password)
    save_teens(teens)
    return True, "Teen account created successfully"
    return True, "Teen account created successfully"

def delete_teen(parent_username, teen_username):
    teens = load_teens()
    if parent_username == 'admin':
        # Admin can delete any teen
        for parent in teens:
            if teen_username in teens[parent]:
                del teens[parent][teen_username]
                save_teens(teens)
                return True
        return False
    else:
        # Regular parent can only delete their own teens
        if parent_username in teens and teen_username in teens[parent_username]:
            del teens[parent_username][teen_username]
            save_teens(teens)
            return True
        return False

def get_teens_for_user(username):
    teens = load_teens()
    if username == 'admin':
        # Admin sees all teens
        all_teens = []
        for parent_teens in teens.values():
            for teen_username in parent_teens:
                all_teens.append({'username': teen_username, 'parent': list(teens.keys())[list(teens.values()).index(parent_teens)]})
        return all_teens
    else:
        # Regular user sees only their teens
        return [{'username': teen, 'parent': username} for teen in teens.get(username, {})]

def get_all_users():
    users = load_users()
    kids = load_kids()
    teens = load_teens()
    all_users = {k: v['password'] if isinstance(v, dict) else v for k, v in users.items()}
    for parent_kids in kids.values():
        all_users.update(parent_kids)
    for parent_teens in teens.values():
        all_users.update(parent_teens)
    return all_users

def get_user_type(username):
    """Determine the type of user: 'admin', 'parent', 'single', 'kid', or 'teen'"""
    if username == 'admin':
        return 'admin'
    
    users = load_users()
    if username in users:
        user_info = users[username]
        if isinstance(user_info, dict):
            return user_info.get('type', 'user')
        else:
            # Legacy format - assume 'user'
            return 'user'
    
    kids = load_kids()
    for parent_kids in kids.values():
        if username in parent_kids:
            return 'kid'
    
    teens = load_teens()
    for parent_teens in teens.values():
        if username in parent_teens:
            return 'teen'
    
    return 'unknown'

def login():
    error = False
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        all_users = get_all_users()
        if username in all_users and all_users[username] == hash_password(password):
            session['username'] = username
            return redirect(url_for('index'))
        else:
            error = True
    return render_template('login.html', error=error)

def logout():
    session.pop('username', None)
    return redirect(url_for('login'))

def change_password():
    username = session.get('username')
    if not username:
        return redirect(url_for('login'))
    if request.method == 'POST':
        current = request.form['current_password']
        new = request.form['new_password']
        confirm = request.form['confirm_password']
        users = load_users()
        user_info = users.get(username)
        if isinstance(user_info, dict):
            current_hashed = user_info['password']
        else:
            current_hashed = user_info
        
        if current_hashed == hash_password(current) and new == confirm:
            if isinstance(user_info, dict):
                users[username]['password'] = hash_password(new)
            else:
                users[username] = hash_password(new)
            save_users(users)
            return redirect(url_for('index'))
        else:
            error = "Invalid current password or passwords do not match."
            return render_template('change_password.html', error=error)
    return render_template('change_password.html')

def create_user(username, password, confirm_password=None, user_type='user'):
    """Create a new user account"""
    # Validate username format - only letters, numbers, and underscores, no spaces
    import re
    if not re.match(r'^[a-zA-Z0-9_]+$', username):
        return False, "Username must contain only letters, numbers, and underscores, no spaces or other special characters"
    
    if confirm_password is not None and password != confirm_password:
        return False, "Passwords do not match"

    # Check for username uniqueness across all user types
    if _username_exists_anywhere(username):
        return False, "Username already exists"

    users = load_users()
    users[username] = {'password': hash_password(password), 'type': user_type}
    save_users(users)

    return True, "User created successfully"

def delete_user(username):
    """Delete a user account and their iCloud folders"""
    users = load_users()
    if username in users and username not in ['admin', 'host']:
        # Handle both old string format and new dict format
        if isinstance(users[username], dict):
            user_type = users[username].get('type', 'user')
        else:
            user_type = 'user'  # Default for old format

        # Delete user from users file
        del users[username]
        save_users(users)

        # Delete local folders for all users
        try:
            import shutil
            local_user_dir = os.path.join(os.path.dirname(__file__), '..', '..', '00_server-storage', username)
            if os.path.exists(local_user_dir):
                shutil.rmtree(local_user_dir)
                print(f"Deleted local folders for user {username}")
        except Exception as e:
            print(f"Warning: Could not delete local folders for user {username}: {e}")

        # Delete iCloud folders for parent and single users asynchronously
        if user_type in ['parent', 'single']:
            def delete_folders_async():
                try:
                    from icloud_service import delete_user_folders
                    delete_user_folders(username)
                except Exception as e:
                    print(f"Warning: Could not delete iCloud folders for user {username}: {e}")

            import threading
            thread = threading.Thread(target=delete_folders_async, daemon=True)
            thread.start()

        return True
    return False

KIDS_FILE = os.path.join(os.path.dirname(__file__), 'kids.json')

def load_kids():
    if os.path.exists(KIDS_FILE):
        with open(KIDS_FILE, 'r') as f:
            return json.load(f)
    return {}

def save_kids(kids):
    with open(KIDS_FILE, 'w') as f:
        json.dump(kids, f)

def create_kid(parent_username, kid_username, password, confirm_password=None):
    # Validate username format - only letters and numbers, no spaces
    import re
    if not re.match(r'^[a-zA-Z0-9]+$', kid_username):
        return False, "Username must contain only letters and numbers, no spaces or special characters"
    
    if confirm_password is not None and password != confirm_password:
        return False, "Passwords do not match"
    
    # Check for username uniqueness across all user types
    if _username_exists_anywhere(kid_username):
        return False, "Username already exists"
    
    kids = load_kids()
    teens = load_teens()
    
    # Check total family accounts limit (10)
    current_kids = len(kids.get(parent_username, {}))
    current_teens = len(teens.get(parent_username, {}))
    if current_kids + current_teens >= 10:
        return False, "Maximum 10 family accounts allowed per parent"
    
    if parent_username not in kids:
        kids[parent_username] = {}
    kids[parent_username][kid_username] = hash_password(password)
    save_kids(kids)
    return True, "Kid account created successfully"

def delete_kid(parent_username, kid_username):
    kids = load_kids()
    if parent_username == 'admin':
        # Admin can delete any kid
        for parent in kids:
            if kid_username in kids[parent]:
                del kids[parent][kid_username]
                save_kids(kids)
                return True
        return False
    else:
        # Regular parent can only delete their own kids
        if parent_username in kids and kid_username in kids[parent_username]:
            del kids[parent_username][kid_username]
            save_kids(kids)
            return True
        return False

def get_kids_for_user(username):
    kids = load_kids()
    if username == 'admin':
        # Admin sees all kids
        all_kids = []
        for parent_kids in kids.values():
            for kid_username in parent_kids:
                all_kids.append({'username': kid_username, 'parent': list(kids.keys())[list(kids.values()).index(parent_kids)]})
        return all_kids
    else:
        # Regular user sees only their kids
        return [{'username': kid, 'parent': username} for kid in kids.get(username, {})]

def create_teen(parent_username, teen_username, password, confirm_password=None):
    # Validate username format - only letters and numbers, no spaces
    import re
    if not re.match(r'^[a-zA-Z0-9]+$', teen_username):
        return False, "Username must contain only letters and numbers, no spaces or special characters"
    
    if confirm_password is not None and password != confirm_password:
        return False, "Passwords do not match"
    
    # Check for username uniqueness across all user types
    if _username_exists_anywhere(teen_username):
        return False, "Username already exists"
    
    teens = load_teens()
    kids = load_kids()
    
    # Check total family accounts limit (10)
    current_kids = len(kids.get(parent_username, {}))
    current_teens = len(teens.get(parent_username, {}))
    if current_kids + current_teens >= 10:
        return False, "Maximum 10 family accounts allowed per parent"
    
    if parent_username not in teens:
        teens[parent_username] = {}
    teens[parent_username][teen_username] = hash_password(password)
    save_teens(teens)
    return True, "Teen account created successfully"

def change_kid_password(parent_username, kid_username, new_password, confirm_password):
    if new_password != confirm_password:
        return False, "Passwords do not match"
    kids = load_kids()
    if parent_username == 'admin':
        # Admin can change any kid's password
        for parent in kids:
            if kid_username in kids[parent]:
                kids[parent][kid_username] = hash_password(new_password)
                save_kids(kids)
                return True, "Kid password changed successfully"
        return False, "Kid not found"
    else:
        # Regular parent can only change their own kids' passwords
        if parent_username in kids and kid_username in kids[parent_username]:
            kids[parent_username][kid_username] = hash_password(new_password)
            save_kids(kids)
            return True, "Kid password changed successfully"
        return False, "Kid not found"

def change_teen_password(parent_username, teen_username, new_password, confirm_password):
    if new_password != confirm_password:
        return False, "Passwords do not match"
    teens = load_teens()
    if parent_username == 'admin':
        # Admin can change any teen's password
        for parent in teens:
            if teen_username in teens[parent]:
                teens[parent][teen_username] = hash_password(new_password)
                save_teens(teens)
                return True, "Teen password changed successfully"
        return False, "Teen not found"
    else:
        # Regular parent can only change their own teens' passwords
        if parent_username in teens and teen_username in teens[parent_username]:
            teens[parent_username][teen_username] = hash_password(new_password)
            save_teens(teens)
            return True, "Teen password changed successfully"
        return False, "Teen not found"

def change_user_password(admin_username, target_username, new_password, confirm_password):
    """Admin can change any user's password (except admin's own password should be changed via settings)"""
    if admin_username != 'admin':
        return False, "Only admin can change user passwords"
    if new_password != confirm_password:
        return False, "Passwords do not match"
    
    users = load_users()
    if target_username in users and target_username != 'admin':
        users[target_username] = hash_password(new_password)
        save_users(users)
        return True, "User password changed successfully"
    return False, "User not found or cannot change admin password"

def change_current_user_password(username, current_password, new_password, confirm_password):
    """Allow any user to change their own password"""
    if new_password != confirm_password:
        return False, "Passwords do not match"
    
    users = load_users()
    if username not in users:
        return False, "User not found"
    
    user_info = users[username]
    if isinstance(user_info, dict):
        stored_password = user_info['password']
    else:
        stored_password = user_info
    
    if stored_password != hash_password(current_password):
        return False, "Current password is incorrect"
    
    # Update password
    if isinstance(user_info, dict):
        users[username]['password'] = hash_password(new_password)
    else:
        users[username] = hash_password(new_password)
    save_users(users)
    return True, "Password changed successfully"

def get_organized_users():
    """Return users organized by type: admin, host, regular users, and their kids/teens"""
    users = load_users()
    kids = load_kids()
    teens = load_teens()
    
    organized = {
        'admin': ['admin'] if 'admin' in users else [],
        'host': ['host'] if 'host' in users else [],
        'regular_users': [],
        'family_accounts': {}
    }
    
    # Add kids and teens for each parent (excluding admin, but including host's kids/teens as family accounts)
    for parent in users.keys():
        if parent not in ['admin']:
            parent_kids = list(kids.get(parent, {}).keys())
            parent_teens = list(teens.get(parent, {}).keys())
            
            if parent_kids or parent_teens:
                # This parent has children, so add to family_accounts
                organized['family_accounts'][parent] = {
                    'kids': parent_kids,
                    'teens': parent_teens
                }
    
    # Add single users (non-parent users) to regular_users
    for user in users.keys():
        if user not in ['admin', 'host'] and user not in organized['family_accounts']:
            organized['regular_users'].append(user)
    
    return organized