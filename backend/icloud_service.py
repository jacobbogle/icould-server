import sys
import os
import json
import threading
import base64
from pyicloud import PyiCloudService

CREDENTIALS_FILE = os.path.join(os.path.dirname(__file__), 'icloud_credentials.json')
AUTH_STATE_FILE = os.path.join(os.path.dirname(__file__), 'icloud_auth_state.json')
FILES_DATA_FILE = os.path.join(os.path.dirname(__file__), 'icloud_files_data.json')

api = None
authenticated = False
requires_2fa = False
directory = ''
folder = None
extensions_audiobooks = ('.m4a', '.m4b')
extensions_music = ('.mp3', '.wav', '.flac', '.aac', '.ogg')
extensions_ebooks = ('.epub', '.mobi', '.azw', '.pdf')
extensions_documents = ('.doc', '.docx', '.txt', '.rtf', '.odt')
extensions = extensions_audiobooks + extensions_music + extensions_ebooks + extensions_documents
files_audiobooks = {}
files_music = {}
files_ebooks = {}
files_documents = {}
files = {}  # Combined dictionary of all files
user_files = {}  # Files organized by user: {'username': {'audiobooks': {}, 'music': {}, 'ebooks': {}, 'documents': {}}}

def load_auth_state():
    """Load authentication state from file"""
    if os.path.exists(AUTH_STATE_FILE):
        try:
            with open(AUTH_STATE_FILE, 'r') as f:
                state = json.load(f)
                global authenticated, folder
                authenticated = state.get('authenticated', False)
                # Note: folder object cannot be serialized, so we don't restore it
                print(f"DEBUG: Loaded auth state - authenticated: {authenticated}")
        except Exception as e:
            print(f"DEBUG: Error loading auth state: {e}")

def save_auth_state():
    """Save authentication state to file"""
    try:
        state = {
            'authenticated': authenticated
        }
        with open(AUTH_STATE_FILE, 'w') as f:
            json.dump(state, f)
        print(f"DEBUG: Saved auth state - authenticated: {authenticated}")
    except Exception as e:
        print(f"DEBUG: Error saving auth state: {e}")

# Load auth state on module import
load_auth_state()

def save_files_data():
    """Save files data to file (only paths, not objects)"""
    try:
        # Convert user_files to serializable format (just the paths)
        serializable_data = {}
        for user, media_data in user_files.items():
            serializable_data[user] = {}
            for media_type, files_dict in media_data.items():
                serializable_data[user][media_type] = list(files_dict.keys())
        
        with open(FILES_DATA_FILE, 'w') as f:
            json.dump(serializable_data, f)
        print(f"DEBUG: Saved files data for {len(serializable_data)} users")
    except Exception as e:
        print(f"DEBUG: Error saving files data: {e}")

def load_files_data():
    """Load files data from file"""
    global user_files
    if os.path.exists(FILES_DATA_FILE):
        try:
            with open(FILES_DATA_FILE, 'r') as f:
                data = json.load(f)
            
            # Reconstruct user_files structure (without actual file objects)
            for user, media_data in data.items():
                if user not in user_files:
                    user_files[user] = {'audiobooks': {}, 'music': {}, 'ebooks': {}, 'documents': {}}
                for media_type, file_paths in media_data.items():
                    for path in file_paths:
                        # Create dummy objects for the paths (we'll replace with real objects when refreshed)
                        user_files[user][media_type][path] = f"dummy_object_for_{path}"
            
            print(f"DEBUG: Loaded files data for {len(data)} users")
        except Exception as e:
            print(f"DEBUG: Error loading files data: {e}")

# Load files data on module import
load_files_data()

def load_credentials():
    """Load and decode base64-encoded iCloud credentials"""
    if os.path.exists(CREDENTIALS_FILE):
        with open(CREDENTIALS_FILE, 'r') as f:
            data = json.load(f)
            # Decode the base64 encoded credentials
            try:
                decoded_id = base64.b64decode(data.get('apple_id', '')).decode('utf-8')
                decoded_password = base64.b64decode(data.get('apple_password', '')).decode('utf-8')
                return {'apple_id': decoded_id, 'apple_password': decoded_password}
            except Exception as e:
                print(f"DEBUG: Error decoding credentials: {e}")
                return {}
    return {}

def save_credentials(apple_id, apple_password):
    """Encode and save iCloud credentials with base64 for basic security"""
    # Encode credentials with base64 for basic obfuscation
    encoded_id = base64.b64encode(apple_id.encode('utf-8')).decode('utf-8')
    encoded_password = base64.b64encode(apple_password.encode('utf-8')).decode('utf-8')
    
    with open(CREDENTIALS_FILE, 'w') as f:
        json.dump({'apple_id': encoded_id, 'apple_password': encoded_password}, f)

def authenticate(twofa_code=None):
    global api, authenticated, folder, directory, requires_2fa
    creds = load_credentials()
    apple_id = creds.get('apple_id')
    apple_password = creds.get('apple_password')
    if not apple_id or not apple_password:
        return False
    
    # Always ensure api is created if it doesn't exist
    if api is None:
        api = PyiCloudService(apple_id, apple_password, accept_terms=True)
    
    # Check if we need 2FA
    if api.requires_2fa:
        if twofa_code:
            result = api.validate_2fa_code(twofa_code)
            if result:
                authenticated = True
                requires_2fa = False
            else:
                return False
        else:
            requires_2fa = True
            return '2fa_required'
    else:
        authenticated = True
        requires_2fa = False
    
    if authenticated and folder is None:
        # Create or get the dedicated folder
        folder_name = "00_iCloud-Server"
        try:
            print(f"DEBUG: Trying to access folder {folder_name}")
            temp_folder = api.drive.root[folder_name]
            print(f"DEBUG: temp_folder type: {type(temp_folder)}, value: {temp_folder}")
            folder = temp_folder
            print(f"DEBUG: folder assigned: {folder}")
        except KeyError:
            # Folder doesn't exist, create it
            print(f"DEBUG: Folder {folder_name} doesn't exist, creating it")
            try:
                api.drive.root.mkdir(folder_name)
                temp_folder = api.drive.root[folder_name]
                print(f"DEBUG: Created temp_folder type: {type(temp_folder)}, value: {temp_folder}")
                folder = temp_folder
                print(f"DEBUG: folder assigned after creation: {folder}")
            except Exception as e:
                print(f"DEBUG: Error creating folder: {e}")
                return False
        except Exception as e:
            print(f"DEBUG: Error accessing/creating folder: {e}")
            return False
        
        # Admin folder creation disabled by default
        
        save_auth_state()  # Save the authentication state
        
        # Set up host cloud folders if this is the first time authenticating
        try:
            from host_account_setup import setup_host_cloud_folders
            setup_host_cloud_folders()
        except Exception as e:
            print(f"Warning: Could not set up host cloud folders: {e}")
        
        return True
        
        directory = folder_name
        refresh_files()
    print(f"DEBUG: authenticate returning, folder is: {folder}")
    return authenticated

def refresh_files():
    global files_audiobooks, files_music, files_ebooks, files_documents, files, user_files, authenticated, api, folder
    print(f"DEBUG: refresh_files called, authenticated={authenticated}, folder={folder}")

    # If not authenticated, try to load saved auth state first, then authenticate
    if not authenticated:
        print("DEBUG: Not authenticated, loading saved auth state...")
        load_auth_state()
        
        if not authenticated:
            print("DEBUG: No saved auth state, attempting authentication...")
            auth_result = authenticate()
        if auth_result == '2fa_required':
            print("DEBUG: 2FA required but not provided")
            files_audiobooks = {}
            files_music = {}
            files_ebooks = {}
            files_documents = {}
            files = {}
            user_files = {}
            return
        elif not auth_result:
            print("DEBUG: Authentication failed")
            files_audiobooks = {}
            files_music = {}
            files_ebooks = {}
            files_documents = {}
            files = {}
            user_files = {}
            return

    if folder is None:
        print("DEBUG: No folder available, trying to access existing folder...")
        try:
            creds = load_credentials()
            if not api and creds.get('apple_id') and creds.get('apple_password'):
                api = PyiCloudService(creds['apple_id'], creds['apple_password'])
            if api:
                folder_name = "00_iCloud-Server"
                temp_folder = api.drive.root[folder_name]
                folder = temp_folder
                print(f"DEBUG: Recovered folder: {folder}")
            else:
                print("DEBUG: No API instance available")
                authenticated = False
                save_auth_state()
        except Exception as e:
            print(f"DEBUG: Error recovering folder: {e}")
            authenticated = False
            save_auth_state()
            files_audiobooks = {}
            files_music = {}
            files_ebooks = {}
            files_documents = {}
            files = {}
            user_files = {}
            return

    files_audiobooks = {}
    files_music = {}
    files_ebooks = {}
    files_documents = {}
    files = {}
    user_files = {}

    print(f"DEBUG: Cleared files dict, id: {id(files)}")

    print(f"DEBUG: Scanning folder: {folder.name}")
    # Scan all children of the main folder
    for child in folder.get_children():
        print(f"DEBUG: Found child: {child.name} (type: {child.type})")
        if child.type == 'folder' and child.name != 'admin':  # User folders
            username = child.name
            print(f"DEBUG: Processing user folder: {username}")
            user_files[username] = {
                'audiobooks': {},
                'music': {},
                'ebooks': {},
                'documents': {}
            }
            # Scan files in this user folder and subfolders
            try:
                scan_user_folder(child, username, "")
            except Exception as e:
                print(f"DEBUG: Error scanning user folder {username}: {e}")
        elif child.type == 'file':  # Files in main folder (for backward compatibility)
            name_lower = child.name.lower()
            if name_lower.endswith(extensions_audiobooks):
                files_audiobooks[child.name] = child
                files[child.name] = child
            elif name_lower.endswith(extensions_music):
                files_music[child.name] = child
                files[child.name] = child
            elif name_lower.endswith(extensions_ebooks):
                files_ebooks[child.name] = child
                files[child.name] = child
            elif name_lower.endswith(extensions_documents):
                files_documents[child.name] = child
                files[child.name] = child

    print(f"DEBUG: refresh_files completed. Found users: {list(user_files.keys())}, files dict id: {id(files)}, items: {len(files)}")
    for user, data in user_files.items():
        for media_type, files_dict in data.items():
            if files_dict:
                print(f"DEBUG: {user} has {len(files_dict)} {media_type} files: {list(files_dict.keys())}")
    
    # Save the files data to persist across module reloads
    save_files_data()

def scan_user_folder(user_folder, username, current_path):
    """Recursively scan a user folder and organize files by type with path information"""
    print(f"DEBUG: Scanning user folder {username}, path: '{current_path}'")
    try:
        children = list(user_folder.get_children())
        print(f"DEBUG: Found {len(children)} items in {username}/{current_path}")
        for item in children:
            print(f"DEBUG: Processing item: {item.name} (type: {item.type})")
            if item.type == 'file':
                print(f"DEBUG: Item object type: {type(item)}, has open method: {hasattr(item, 'open')}")
                name_lower = item.name.lower()
                file_path = f"{current_path}/{item.name}" if current_path else item.name
                print(f"DEBUG: Processing file: {file_path}")
                
                # Determine category based on folder path first, then extension
                category = None
                if '/audiobooks/' in file_path or file_path.startswith('audiobooks/'):
                    category = 'audiobooks'
                elif '/music/' in file_path or file_path.startswith('music/'):
                    category = 'music'
                elif '/ebooks/' in file_path or file_path.startswith('ebooks/'):
                    category = 'ebooks'
                elif '/documents/' in file_path or file_path.startswith('documents/'):
                    category = 'documents'
                else:
                    # Fallback to extension-based categorization
                    if name_lower.endswith(extensions_audiobooks):
                        category = 'audiobooks'
                    elif name_lower.endswith(extensions_music):
                        category = 'music'
                    elif name_lower.endswith(extensions_ebooks):
                        category = 'ebooks'
                    elif name_lower.endswith(extensions_documents):
                        category = 'documents'
                
                if category:
                    print(f"DEBUG: Found {category}: {file_path}")
                    print(f"DEBUG: Storing in files dict with key: {item.name}")
                    if category == 'audiobooks':
                        files_audiobooks[item.name] = item
                        files[item.name] = item
                        user_files[username]['audiobooks'][file_path] = item
                    elif category == 'music':
                        files_music[item.name] = item
                        files[item.name] = item
                        user_files[username]['music'][file_path] = item
                    elif category == 'ebooks':
                        files_ebooks[item.name] = item
                        files[item.name] = item
                        user_files[username]['ebooks'][file_path] = item
                    elif category == 'documents':
                        files_documents[item.name] = item
                        files[item.name] = item
                        user_files[username]['documents'][file_path] = item
                    print(f"DEBUG: Files dict now has {len(files)} items")
                else:
                    print(f"DEBUG: File {file_path} doesn't match any media type")
            elif item.type == 'folder':
                # Recursively scan subfolders
                subfolder_path = f"{current_path}/{item.name}" if current_path else item.name
                print(f"DEBUG: Recursing into subfolder: {subfolder_path}")
                scan_user_folder(item, username, subfolder_path)
    except Exception as e:
        print(f"DEBUG: Error scanning folder {current_path} for user {username}: {e}")

def is_registered():
    creds = load_credentials()
    return bool(creds.get('apple_id') and creds.get('apple_password'))

def create_user_folders(username, user_type):
    """Create iCloud folder structure for a new user"""
    print(f"Creating iCloud folders for user {username} (type: {user_type})")
    global api, folder

    if not api or not folder:
        if not authenticate():
            print("iCloud authentication failed")
            return False

    if not folder:
        print("No iCloud folder available")
        return False

    # Create user folder with retry logic for iCloud eventual consistency
    user_folder = _create_user_folder_with_retry(username)
    if user_folder is None:
        print(f"User folder {username} created but not immediately accessible (normal for iCloud)")
        return True  # Folder was created, just not accessible yet

    # Create subfolders if user folder is accessible
    try:
        create_user_subfolders(username, user_type, user_folder)
        print(f"Subfolder creation completed for {username}")
    except Exception as e:
        print(f"Warning: Could not create subfolders for user {username}: {e}")

    return True

def _create_user_folder_with_retry(username):
    """Create user folder with retry logic for iCloud eventual consistency"""
    import time

    # Check if folder already exists
    try:
        return folder[username]
    except KeyError:
        pass

    # Create the folder
    try:
        folder.mkdir(username)
        print(f"Created user folder {username}")
    except Exception as e:
        print(f"Error creating user folder '{username}': {e}")
        return None

    # Wait for folder to become accessible (iCloud eventual consistency)
    max_retries = 10
    retry_delay = 5

    for attempt in range(max_retries):
        time.sleep(retry_delay)
        try:
            api.drive.root  # Refresh drive state
            return folder[username]
        except KeyError:
            if attempt == max_retries - 1:
                print(f"User folder {username} not accessible after {max_retries} attempts")
                return None

    return None

def create_user_subfolders(username, user_type, user_folder):
    """Create subfolder structure and placeholder files"""
    print(f"Creating subfolders for {username} (type: {user_type})")

    media_folders = ['audiobooks', 'documents', 'ebooks', 'music']

    if user_type in ['parent', 'single']:
        _create_media_folders(user_folder, 'my_media', media_folders, username)

    if user_type == 'parent':
        _create_media_folders(user_folder, 'kids', media_folders, username)
        _create_media_folders(user_folder, 'teens', media_folders, username)

    print(f"Subfolder creation completed for {username}")

def _create_media_folders(user_folder, top_folder_name, media_folders, username):
    """Create a top-level media folder with subfolders and placeholder files"""
    try:
        top_folder = user_folder[top_folder_name]
        print(f"{top_folder_name} folder already exists for {username}")
    except KeyError:
        print(f"Creating {top_folder_name} folder for {username}")
        user_folder.mkdir(top_folder_name)
        import time
        time.sleep(2)  # Wait for folder creation
        top_folder = user_folder[top_folder_name]

    # Create media subfolders
    for media_type in media_folders:
        _create_media_subfolder(top_folder, media_type, top_folder_name, username)

def _create_media_subfolder(parent_folder, media_type, parent_name, username):
    """Create a media subfolder and its placeholder file"""
    try:
        media_folder = parent_folder[media_type]
        print(f"{media_type} subfolder already exists in {parent_name}")
    except KeyError:
        print(f"Creating {media_type} subfolder in {parent_name}")
        parent_folder.mkdir(media_type)
        import time
        time.sleep(1)
        media_folder = parent_folder[media_type]

    # Create placeholder file
    _create_placeholder_file(media_folder, media_type, parent_name, username)

def _upload_text_file(folder, filename, content):
    """Upload a text file to an iCloud folder"""
    import tempfile
    import os

    with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as temp_file:
        temp_file.write(content)
        temp_file_path = temp_file.name

    try:
        with open(temp_file_path, 'rb') as f:
            folder.upload(f, filename=filename)
        print(f"Uploaded {filename}")
    except Exception as e:
        print(f"Error uploading {filename}: {e}")
    finally:
        os.unlink(temp_file_path)

def delete_user_folders(username):
    """Delete iCloud folder structure for a user"""
    print(f"DEBUG: create_user_subfolders called with username={username}, user_type={user_type}")
    global api, folder
    
    if not api or not folder:
        print("DEBUG: iCloud not authenticated, attempting authentication")
        auth_result = authenticate()
        if not auth_result:
            print("DEBUG: Authentication failed")
            return False
        print("DEBUG: Authentication successful")
    
    if not folder:
        print("DEBUG: No folder available")
        return False
    
    import time
    
    # Get user folder (should already exist)
    try:
        user_folder = folder[username]
        print(f"DEBUG: Found user folder {username}")
    except KeyError:
        print(f"DEBUG: User folder {username} does not exist - cannot create subfolders")
        return False
    
    # Create my_media folder for all users
    try:
        my_media_folder = user_folder['my_media']
        print(f"DEBUG: my_media folder already exists for {username}")
    except KeyError:
        try:
            user_folder.mkdir('my_media')
            print(f"DEBUG: Created my_media folder for {username}")
        except Exception as e:
            print(f"Error creating my_media folder for '{username}': {e}")
            return False
        
        # Wait for my_media folder creation
        time.sleep(2)
        try:
            api.drive.root
        except:
            pass
    
    # Try to get my_media folder
    try:
        my_media_folder = user_folder['my_media']
    except KeyError:
        print(f"DEBUG: my_media folder not accessible yet for {username}")
        return True  # Continue anyway - folder was created
    
    # Create content folders in my_media
    content_folders = ['audiobooks', 'documents', 'ebooks', 'music']
    for content_folder in content_folders:
        try:
            my_media_folder[content_folder]
            print(f"DEBUG: {content_folder} folder already exists in my_media for {username}")
        except KeyError:
            try:
                my_media_folder.mkdir(content_folder)
                print(f"DEBUG: Created {content_folder} folder in my_media for {username}")
            except Exception as e:
                print(f"Warning: Could not create {content_folder} folder for '{username}': {e}")
        except NameError:
            # my_media_folder not accessible - skip content folders
            print(f"DEBUG: my_media folder not accessible, skipping {content_folder} for {username}")
            break
    
    # For parent users, also create kids and teens folders
    if user_type == 'parent':
        for family_type in ['kids', 'teens']:
            try:
                family_folder = user_folder[family_type]
                print(f"DEBUG: {family_type} folder already exists for {username}")
            except KeyError:
                try:
                    user_folder.mkdir(family_type)
                    print(f"DEBUG: Created {family_type} folder for {username}")
                except Exception as e:
                    print(f"Warning: Could not create {family_type} folder for '{username}': {e}")
                    continue
                
                time.sleep(2)
                try:
                    api.drive.root
                except:
                    pass
            
            # Try to get family folder and create content folders
            try:
                family_folder = user_folder[family_type]
                for content_folder in content_folders:
                    try:
                        family_folder[content_folder]
                        print(f"DEBUG: {content_folder} folder already exists in {family_type} for {username}")
                    except KeyError:
                        try:
                            family_folder.mkdir(content_folder)
                            print(f"DEBUG: Created {content_folder} folder in {family_type} for {username}")
                        except Exception as e:
                            print(f"Warning: Could not create {content_folder} folder in {family_type} for '{username}': {e}")
            except KeyError:
                # Family folder created but not accessible - this is OK
                print(f"DEBUG: {family_type} folder not accessible yet for {username}")
    
    return True

def delete_user_folders(username):
    """Delete iCloud folder structure for a user"""
    print(f"DEBUG: delete_user_folders called with username={username}")
    global api, folder
    
    if not api or not folder:
        print("DEBUG: iCloud not authenticated, attempting authentication")
        # Try to authenticate if not already done
        auth_result = authenticate()
        if not auth_result:
            print("DEBUG: Authentication failed")
            return False
        print("DEBUG: Authentication successful")
    
    if not folder:
        print("DEBUG: No folder available")
        return False
    
    try:
        # Check if user folder exists
        user_folder = folder[username]
        print(f"DEBUG: Found user folder {username}, attempting to delete")
        
        # Delete the entire user folder and all contents
        user_folder.delete()
        print(f"DEBUG: Successfully deleted user folder {username}")
        return True
        
    except KeyError:
        print(f"DEBUG: User folder {username} does not exist, nothing to delete")
        return True  # Not an error if folder doesn't exist
    except Exception as e:
        print(f"Error deleting user folder '{username}': {e}")
        return False