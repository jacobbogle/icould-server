import sys
import os
import json
from pyicloud import PyiCloudService

CREDENTIALS_FILE = os.path.join(os.path.dirname(__file__), 'icloud_credentials.json')

api = None
authenticated = False
requires_2fa = False
directory = ''
folder = None
extensions_audiobooks = ('.m4a', '.m4b')
extensions_music = ('.mp3', '.wav', '.flac', '.aac', '.ogg')
extensions_ebooks = ('.epub', '.mobi', '.azw', '.pdf')
extensions_documents = ('.doc', '.docx', '.txt', '.rtf', '.odt')
files_audiobooks = {}
files_music = {}
files_ebooks = {}
files_documents = {}

def load_credentials():
    if os.path.exists(CREDENTIALS_FILE):
        with open(CREDENTIALS_FILE, 'r') as f:
            return json.load(f)
    return {}

def save_credentials(apple_id, apple_password):
    with open(CREDENTIALS_FILE, 'w') as f:
        json.dump({'apple_id': apple_id, 'apple_password': apple_password}, f)

def authenticate(twofa_code=None):
    global api, authenticated, folder, directory, requires_2fa
    creds = load_credentials()
    apple_id = creds.get('apple_id')
    apple_password = creds.get('apple_password')
    if not apple_id or not apple_password:
        return False
    
    if api is None:
        api = PyiCloudService(apple_id, apple_password)
    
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
            folder = api.drive.root[folder_name]
        except KeyError:
            # Folder doesn't exist, create it
            api.drive.root.mkdir(folder_name)
            folder = api.drive.root[folder_name]
        
        # Create or get the admin folder inside 00_iCloud-Server
        admin_folder_name = "admin"
        try:
            admin_folder = folder[admin_folder_name]
        except KeyError:
            # Admin folder doesn't exist, create it
            folder.mkdir(admin_folder_name)
            admin_folder = folder[admin_folder_name]
            
            # Create the subfolders inside admin folder
            subfolders = ['my_media', 'teens', 'kids']
            for subfolder_name in subfolders:
                try:
                    admin_folder[subfolder_name]
                except KeyError:
                    # Subfolder doesn't exist, create it
                    admin_folder.mkdir(subfolder_name)
        
        directory = folder_name
        refresh_files()
    return authenticated

def refresh_files():
    global files_audiobooks, files_music, files_ebooks, files_documents
    if not authenticated or folder is None:
        files_audiobooks = {}
        files_music = {}
        files_ebooks = {}
        files_documents = {}
        return
    files_audiobooks = {}
    files_music = {}
    files_ebooks = {}
    files_documents = {}
    for child in folder.get_children():
        if child.type == 'file':
            name_lower = child.name.lower()
            if name_lower.endswith(extensions_audiobooks):
                files_audiobooks[child.name] = child
            elif name_lower.endswith(extensions_music):
                files_music[child.name] = child
            elif name_lower.endswith(extensions_ebooks):
                files_ebooks[child.name] = child
            elif name_lower.endswith(extensions_documents):
                files_documents[child.name] = child

def is_registered():
    creds = load_credentials()
    return bool(creds.get('apple_id') and creds.get('apple_password'))