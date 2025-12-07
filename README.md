# iCloud Server

A Flask-based web application for managing iCloud Drive folders and user accounts with simplified folder creation.

## 🎵 Features

### Core Functionality
- **iCloud Drive Integration**: Seamlessly access and manage folders in iCloud Drive
- **User Folder Creation**: Automatic creation of main user folders in iCloud Drive
- **Real-Time Sync**: WebSocket-based synchronization with instant file updates
- **Simplified Architecture**: Focused on basic user folder management without complex hierarchies

### Real-Time Synchronization
- **WebSocket Communication**: Bidirectional real-time communication between server and clients
- **Instant File Updates**: Automatic UI updates when iCloud files change
- **Manual Sync Control**: On-demand synchronization with visual feedback
- **Auto-Sync Mode**: Configurable automatic background synchronization
- **Connection Status**: Real-time connection monitoring and status indicators

### User Management System
- **Basic Accounts**: Admin, Parent, and Single User accounts
- **Role-Based Access**: Different permissions per user type
- **Account Creation**: Streamlined creation of user accounts with automatic folder setup

### Security & Authentication
- **Secure Login**: Session-based authentication with password hashing
- **Double Password Confirmation**: All password changes and account creation require confirmation
- **Admin Panel**: Complete user management interface for administrators

## 🔄 WebSocket Real-Time Sync

The application includes advanced WebSocket-based synchronization for improved iCloud integration:

### WebSocket Features
- **Real-Time Updates**: Instant UI updates when iCloud files change
- **Manual Sync**: On-demand synchronization with progress feedback
- **Auto-Sync Mode**: Configurable automatic background sync (default: 5 minutes)
- **Connection Monitoring**: Real-time connection status and error reporting
- **File Change Notifications**: Live notifications for file additions/changes

### WebSocket Events
- `connect`/`disconnect`: Connection status
- `sync_started`: Manual sync initiated
- `sync_completed`: Sync finished with file count updates
- `sync_error`: Sync failures with error details
- `file_change`: Individual file changes
- `auto_sync_started`/`auto_sync_stopped`: Auto-sync status

### Admin Controls
Admin users see enhanced sync controls in the header:
- **🔄 Refresh Files**: Traditional polling-based refresh
- **⚡ Sync Now**: WebSocket-triggered manual sync
- **▶️ Auto Sync**: Start automatic background sync
- **⏹️ Stop Auto**: Stop automatic sync
- **Status Indicator**: Real-time sync status display

### Technical Implementation
- **Flask-SocketIO**: Server-side WebSocket handling
- **Socket.IO Client**: Browser-based real-time communication
- **Threading**: Non-blocking sync operations
- **Connection Pooling**: Efficient client management
- **Error Recovery**: Automatic reconnection and retry logic

## 📁 Project Structure

```
iCloud-Server/
├── backend/                          # Python application code
│   ├── app.py                       # Main Flask application with SocketIO
│   ├── auth.py                      # Authentication & user management
│   ├── routes.py                    # Route handlers & business logic
│   ├── icloud_service.py            # iCloud Drive integration
│   ├── websocket_service.py         # WebSocket sync service
│   ├── config.py                    # Configuration & environment variables
│   ├── requirements.txt             # Python dependencies
│   ├── .env.example                 # Environment variables template
│   ├── users.json                   # User account storage
│   └── icloud_credentials.json      # iCloud authentication data
├── frontend/                        # Frontend assets
│   ├── templates/                   # Jinja2 HTML templates
│   │   ├── index.html              # Main application interface
│   │   ├── login.html              # Login page
│   │   └── tabs/                   # Tab-specific templates
│   │       ├── _audiobooks_tab.html
│   │       ├── _music_tab.html
│   │       ├── _ebooks_tab.html
│   │       ├── _documents_tab.html
│   │       ├── _family_tab.html    # Combined kids/teens management
│   │       ├── _settings_tab.html
│   │       ├── _sync_tab.html
│   │       └── _users_tab.html     # Admin user management
│   └── static/                     # CSS, JS, images (if any)
├── .gitignore                      # Git ignore rules
└── README.md                       # This file
```

## 🚀 Quick Start

### Prerequisites
- Python 3.8+
- Apple ID with iCloud Drive access
- Git (for cloning/updating)

### Installation

1. **Clone the repository:**
   ```bash
   git clone https://github.com/yourusername/icould-server.git
   cd icould-server
   ```

2. **Install Python dependencies:**
   ```bash
   pip install -r backend/requirements.txt
   ```

3. **Configure environment variables:**
   ```bash
   cd backend
   cp .env.example .env
   ```
   Edit `.env` with your credentials:
   ```env
   APPLE_ID=your_apple_id@example.com
   APPLE_PASSWORD=your_apple_password
   SECRET_KEY=your_random_secret_key_here
   ```

4. **Run the server:**
   ```bash
   # On Windows
   python app.py

   # On Linux/Mac
   python app.py
   ```
   
   **Note:** In production mode (`FLASK_ENV=production`), default accounts and local folders are created only on first install. iCloud folders are created in three phases when cloud service authentication succeeds:
   
   1. **Phase 1**: Creates the main user folder (`00_host`)
   2. **Phase 2**: Creates organization folders (`kids`, `teens`, `my_media`) within `00_host` in parallel
   3. **Phase 3**: For each organization folder, creates media folders (`audiobooks`, `ebooks`, `music`, `documents`) in parallel (3 sequential operations, each with 4 parallel folder creations)
   
   This optimized phased approach removes unnecessary accessibility checks and existence verification for maximum speed while maintaining iCloud eventual consistency compatibility. Failed operations (503 Service Unavailable) are automatically retried up to 3 times with 2-second delays.
   
   **Fast Method (Recommended):** The `fast` method uses the same three-phase structure but maximizes parallel processing within each phase:
   - **Phase 1**: Creates `00_host` folder
   - **Phase 2**: Creates all organization folders (`kids`, `teens`, `my_media`) in parallel (3 folders at once)
   - **Phase 3**: Creates ALL media folders in one massive parallel operation (12 folders at once)
   
   This approach is significantly faster than the standard phased method while maintaining the same reliability through the same retry logic and iCloud eventual consistency handling.
   
   **Async Method (Experimental):** Uses Python's asyncio for parallel processing instead of threads. Maintains the same three-phase structure but processes operations concurrently using async/await patterns. May provide better performance in high-concurrency scenarios.
   
   **Concurrent Methods (Experimental):** Uses multiprocessing for true concurrent processing across CPU cores. Each folder creation runs in a separate process with its own iCloud authentication. Two variants available:
   - `concurrent`: Uses three-phase structure with concurrent processing within each phase
   - `concurrent-phase`: Same as `concurrent` (legacy naming)

   ### Performance Comparison

   | Method | Parallelism Type | Reliability | Speed | Use Case |
   |--------|------------------|-------------|-------|----------|
   | **Standard Phased** | Thread-based (4 folders/phase) | High | Moderate | Production default |
   | **Fast Phased** | Thread-based (12 folders Phase 3) | High | Fast | Speed-optimized production |
   | **Async Phased** | Async concurrent | High | Fast | High-concurrency scenarios |
   | **Concurrent Phased** | Multi-process (up to 8 cores) | High | Fastest | Maximum parallel processing |
   
   **Note on iCloud Eventual Consistency:** Some folders may show creation confirmations but take time to appear in iCloud Drive. This is normal behavior - the folders are created successfully but may take time to sync across all devices.
   
   **Note on iCloud Eventual Consistency:** Some folders may show "Service Unavailable (503)" errors during creation but will appear in iCloud Drive shortly after. This is normal behavior - the folders are created successfully but may take time to sync across all devices.
   
   **Manual iCloud Folder Setup** (if needed):
   ```bash
   # Delete existing 00_host folder and wait 6 seconds (for testing)
   python test_phased_icloud.py delete
   
   # Phase 1: Create 00_host folder
   python test_phased_icloud.py phase1
   
   # Phase 2: Create organization folders in parallel
   python test_phased_icloud.py phase2
   
   # Phase 3: Create media folders in parallel
   python test_phased_icloud.py phase3
   
   # FAST METHOD (optimized phased approach - recommended for speed):
   python test_phased_icloud.py fast
   
   # ASYNC METHOD (experimental - uses asyncio for parallel processing):
   python test_phased_icloud.py async
   
   # CONCURRENT METHODS (experimental - uses multiprocessing for true concurrent processing):
   python test_phased_icloud.py concurrent        # Massive parallel across all folders
   python test_phased_icloud.py concurrent-phase  # Three-phase concurrent processing
   ```
   
   **Alternative manual commands** (if test script not available):
   ```bash
   # Delete existing 00_host folder and wait 6 seconds (for testing)
   python -c "from backend.host_account_setup import delete_host_icloud_folder; delete_host_icloud_folder()"
   
   # Phase 1: Create 00_host folder
   python -c "from backend.host_account_setup import setup_host_cloud_folders_phase1; setup_host_cloud_folders_phase1()"
   
   # Phase 2: Create organization folders in parallel
   python -c "from backend.host_account_setup import setup_host_cloud_folders_phase2; setup_host_cloud_folders_phase2()"
   
   # Phase 3: Create media folders in parallel
   python -c "from backend.host_account_setup import setup_host_cloud_folders_phase3; setup_host_cloud_folders_phase3()"
   ```

5. **Access the application:**
   - Open http://127.0.0.1:5000 in your browser
   - Default admin login: `admin` / `password`

## 👥 User Types & Permissions

### Administrator
- Full system access
- User account management
- iCloud connection monitoring
- All content tabs access

### Parent Users
- Family account management (create/manage kids & teens)
- Full content access
- Settings and sync capabilities
- Maximum 10 family accounts

### Single Users
- Individual account access
- Full content access
- Personal settings management

### Kids & Teens
- Restricted content access
- No account management capabilities
- Parental supervision required

## 🔧 Configuration

### iCloud Setup
1. Ensure 2FA is enabled on your Apple ID
2. First run may require manual 2FA verification in browser
3. Credentials are securely stored locally

### iCloud Folder Structure
The application automatically creates main user folders in iCloud Drive:

**Admin Structure** (created during iCloud authentication):
```
iCloud Drive/
└── 00_iCloud-Server/
    └── admin/
```

**User Folders** (created when users are added):
```
iCloud Drive/
└── 00_iCloud-Server/
    ├── admin/
    ├── parent_user1/
    ├── parent_user2/
    ├── single_user1/
    └── single_user2/
```

**User Structures** (created when new users are added):
- **Parent Users**: Full structure with kids and teens folders
- **Single Users**: Only my_media folder structure

```
iCloud Drive/
└── 00_iCloud-Server/
    ├── [username]_parent/           # For parent users
    │   ├── my_media/               # Personal media
    │   │   ├── audiobooks/
    │   │   ├── documents/
    │   │   ├── ebooks/
    │   │   └── music/
    │   ├── kids/                   # Family kids' media
    │   │   ├── audiobooks/
    │   │   ├── documents/
    │   │   ├── ebooks/
    │   │   └── music/
    │   └── teens/                  # Family teens' media
    │       ├── audiobooks/
    │       ├── documents/
    │       ├── ebooks/
    │       └── music/
    └── [username]_single/          # For single users
        └── my_media/               # Personal media only
            ├── audiobooks/
            ├── documents/
            ├── ebooks/
            └── music/
```

This structure mirrors the local admin folder organization and ensures proper categorization of uploaded content.

### Environment Variables
- `APPLE_ID`: Your Apple ID email
- `APPLE_PASSWORD`: Your Apple password
- `SECRET_KEY`: Random string for Flask sessions

### Account Management
- Change default admin password immediately
- Create parent accounts for family management
- Set up kids/teens accounts through Family tab
- Use Settings tab for password changes

## 📱 Usage Guide

### For Administrators
1. **Login** with admin credentials
2. **Users Tab**: Create and manage all user accounts
3. **Monitor iCloud Status**: Check connection in header
4. **Content Management**: Access all media categories

### For Parents
1. **Login** with parent account
2. **Family Tab**: Create and manage kids/teens accounts
3. **Content Access**: Full access to all media types
4. **Settings**: Change passwords and preferences

### For Family Members
1. **Login** with individual credentials
2. **Content Access**: Browse and download available media
3. **Limited Features**: No account management access

### Sync Operations
- **Download from iCloud**: Use content tabs to browse and download
- **Upload to iCloud**: Visit `/sync/<local_directory_path>` to sync local files

## 🔒 Security Features

- **Password Hashing**: All passwords securely hashed with SHA-256
- **Session Management**: Secure Flask sessions with secret keys
- **Double Confirmation**: All password operations require confirmation
- **Role-Based Access**: Granular permissions per user type
- **Account Isolation**: Family accounts properly segregated

## 🛠️ Development

### Adding New Features
1. Backend logic in `backend/routes.py`
2. Authentication in `backend/auth.py`
3. Frontend templates in `frontend/templates/`
4. Update this README for documentation

### File Organization
- Keep user data in JSON files within `backend/`
- Static assets in `frontend/static/`
- Templates follow `_component_tab.html` naming

## 📋 Supported File Formats

### Audio Files
- MP3 (.mp3)
- WAV (.wav)
- FLAC (.flac)
- AAC (.aac)
- OGG (.ogg)
- M4A (.m4a)

### Ebooks
- EPUB (.epub)
- PDF (.pdf)

### Documents
- All file types supported by iCloud Drive

## ⚠️ Important Notes

- **Security**: Change default passwords immediately
- **iCloud 2FA**: Handle two-factor authentication manually on first run
- **Account Limits**: Maximum 10 family accounts per parent
- **File Sync**: Sync operations are one-way (local → iCloud)
- **Browser Compatibility**: Modern browsers recommended

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Test thoroughly
5. Submit a pull request

## 📄 License

This project is open source. Please respect copyright and licensing terms.

---

**Built with Flask, pyicloud, and family-friendly design principles.**