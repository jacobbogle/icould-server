# iCloud-Server Development Roadmap

## 🎯 Project Vision
Transform the current iCloud-based media server into a comprehensive family media management system supporting multiple cloud providers, with a hub-and-spoke architecture featuring specialized player devices for different family members.

## 🏗️ Architecture Overview

### Hub Device (Main Server)
- **Primary Function**: Central media server and management hub
- **Connectivity**: Acts as WiFi router OR connects to home WiFi (with Ethernet fallback)
- **Access**: Local domain/IP address (future: web/app interface)
- **Storage**: Local cache in `.hub-server` (configurable directory)
- **Cloud Sync**: Downloads media from cloud providers (needs internet)

### Player Devices
#### Teen Device
- **Form Factor**: Small wallet-sized device (iPod-like)
- **Capabilities**:
  - Read ebooks
  - Play audiobooks and music
  - Document storage (local + sync to hub)
  - Personal file management
- **Sync Behavior**: Nightly sync, power-on sync, manual button sync
- **Access Control**: Parent-controlled permissions

#### Kid Device
- **Form Factor**: Portable speaker with controls
- **Capabilities**:
  - Audiobooks only
  - Music playlists
  - Simple controls (play/pause, volume, rotary selector)
- **Interface**:
  - Physical buttons: play/pause (hold for power), volume knob
  - Radial dial: 10-position switch for audiobook/playlist selection
  - Small display: Cover art, basic playback info
- **Sync Behavior**: Manual sync only (parent-initiated or power cycle)
- **Offline Operation**: Fully local playback

## ☁️ Cloud Storage Integration

### Supported Providers
1. **iCloud Drive** (Current - PyiCloud)
2. **Dropbox API** (Official, recommended upgrade)
3. **Google Drive API** (Official)
4. **Microsoft OneDrive API** (Official)

### Migration Strategy
- Start with Dropbox as primary alternative to iCloud
- Implement provider abstraction layer
- Allow users to choose primary cloud provider
- Support multiple providers simultaneously

### Cloud Sync Sharing Logic
**Automated sharing classification during cloud downloads with bidirectional sync:**

**Cloud Account Setup:**
- **Auto-Discovery**: App scans for `.hub-server` folder on first connection
- **Auto-Creation**: If `.hub-server` doesn't exist, creates it automatically
- **Host Folder Creation**: Creates user host folders inside `.hub-server` (one-time setup)
- **Naming Convention**: Default "host" name, with future form for custom naming

**Bidirectional Sync Architecture:**
- **True Backup System**: Hub ↔ Cloud synchronization (not just download)
- **Missing File Detection**: 
  - Files in hub but missing from cloud → upload to cloud
  - Files in cloud but missing from hub → download to hub
- **Conflict Resolution**: Timestamp-based conflict resolution
- **Incremental Sync**: Only transfer changed/missing files

**Cloud Folder Structure (Mirrors Local):**
```
.hub-server/
├── [parent_username]/
│   ├── kids/
│   │   ├── audiobooks/
│   │   ├── documents/
│   │   ├── ebooks/
│   │   └── music/
│   ├── teens/
│   │   ├── audiobooks/
│   │   ├── documents/
│   │   ├── ebooks/
│   │   └── music/
│   ├── my_media/
│   │   ├── audiobooks/
│   │   ├── documents/
│   │   ├── ebooks/
│   │   └── music/
│   └── share/  
│       ├── kids/  
│       │   ├── audiobooks/
│       │   ├── documents/
│       │   ├── ebooks/
│       │   └── music/
│       ├── teens/  
│       │   ├── audiobooks/
│       │   ├── documents/
│       │   ├── ebooks/
│       │   └── music/
│       ├── my_media/  
│       │   ├── audiobooks/
│       │   ├── documents/
│       │   ├── ebooks/
│       │   └── music/
├── [single_username]/
    ├── audiobooks/
    ├── documents/
    ├── ebooks/
    ├── music/
    └── share/  
        ├── audiobooks/  
        ├── documents/ 
        ├── ebooks/ 
        └── music/
```

**Shared Media Management:**
- **Dedicated Share Folders**: `share/` subfolder under each user contains shared content
- **Easy Sharing**: Drop files in appropriate `share/` subfolders to make them shared
- **Automatic Indexing**: Hub library index updates when files are added/removed from share folders
- **Cross-Platform Sync**: Changes in cloud share folders automatically sync to hub and vice versa

```python
def sync_cloud_sharing():
    """
    Bidirectional sync between hub and cloud share folders
    """
    # 1. Detect .hub-server folder in cloud
    hub_folder = cloud_service.get_folder('.hub-server')
    if not hub_folder:
        # Create if missing
        hub_folder = cloud_service.create_folder('.hub-server')
    
    # 2. For each user with cloud account
    for username in get_cloud_users():
        user_folder = hub_folder.get_subfolder(username)
        if not user_folder:
            user_folder = hub_folder.create_subfolder(username)
        
        # 3. Sync share subfolders bidirectionally
        share_folders = ['kids', 'teens', 'my_media'] if is_parent(username) else []
        
        for share_type in share_folders:
            cloud_share = user_folder.get_subfolder(f'share/{share_type}')
            hub_share = get_local_share_folder(username, share_type)
            
            # Bidirectional sync: hub ↔ cloud
            sync_bidirectional(hub_share, cloud_share)
        
        # 4. Sync private files (one-way: hub → cloud)
        private_files = get_user_private_files(username)
        cloud_private = user_folder.get_subfolder('private')
        sync_one_way(private_files, cloud_private)
    
    # 5. Update family library index
    update_family_library_index()
```

#### Sync Behavior:
- **Share Folders**: Bidirectional sync (hub ↔ cloud) - true backup
- **Private Files**: One-way sync (hub → cloud) - backup only
- **Auto-Detection**: Files in share subfolders automatically indexed as shared
- **Live Updates**: Library updates when share folder contents change
- **Conflict Resolution**: Last modified wins, with hub taking precedence for ties

## 💾 Local Caching System

### Cache Structure
```
.hub-server/
├── [parent_username]/
│   ├── kids/
│   │   ├── audiobooks/
│   │   ├── documents/
│   │   ├── ebooks/
│   │   └── music/
│   ├── teens/
│   │   ├── audiobooks/
│   │   ├── documents/
│   │   ├── ebooks/
│   │   └── music/
│   ├── my_media/
│   │   ├── audiobooks/
│   │   ├── documents/
│   │   ├── ebooks/
│   │   └── music/
│   └── share/  
│       ├── kids/  
│       │   ├── audiobooks/
│       │   ├── documents/
│       │   ├── ebooks/
│       │   └── music/
│       ├── teens/  
│       │   ├── audiobooks/
│       │   ├── documents/
│       │   ├── ebooks/
│       │   └── music/
│       ├── my_media/  
│       │   ├── audiobooks/
│       │   ├── documents/
│       │   ├── ebooks/
│       │   └── music/
├── [single_username]/
    ├── audiobooks/
    ├── documents/
    ├── ebooks/
    ├── music/
    └── share/  
        ├── audiobooks/  
        ├── documents/ 
        ├── ebooks/ 
        └── music/
```

### Structure Details
- **Parent Users**: 3-level hierarchy (`user/organization/media_type`)
  - `kids/`: Media folders for child users
  - `teens/`: Media folders for teen users  
  - `my_media/`: Parent's personal media folders
  - `share/`: Shared media organized by category (kids/teens/my_media)
- **Single/Regular Users**: 2-level hierarchy (`user/media_type`) + share subfolder
  - Direct media type folders under username
  - `share/`: Shared media subfolders
- **Media Types**: `audiobooks`, `documents`, `ebooks`, `music` (consistent across all users)
- **Shared Media**: Files in `share/` subfolders are automatically indexed as shared

### Cache Management
- **Bidirectional Sync**: Hub ↔ Cloud synchronization (true backup system)
- **Missing File Sync**: Uploads hub files missing from cloud, downloads cloud files missing from hub
- **Automatic Downloads**: Hub downloads from cloud to local storage with sharing classification
- **User Uploads**: Files uploaded to hub go to user's individual folder with explicit sharing tags
- **Share Folder Indexing**: Files placed in `share/` subfolders automatically indexed as shared
- **Dynamic Library Updates**: Hub library index updates automatically when files added/removed from share folders
- **Dual Indexing**: Files exist in one location but appear in multiple access contexts (personal + shared)
- **Permission-Based Access**: Sharing status controls visibility in Family Library vs personal collections
- **Sync Logic**: Devices download assigned media locally for offline playback based on user permissions

## 👥 User Management & Access Control

### User Types
1. **Admin**: Full system access, manages all users and media
2. **Host**: Default parent user (auto-created), manages own family only
3. **Parent**: Manages kids and teens, full media access
4. **Single**: Individual user with full personal access
5. **Teen**: Limited access, parent-controlled permissions
6. **Kid**: Minimal interface, parent-assigned content only

### Account Limitations
- **Parent Accounts**: Maximum 3 parent accounts per hub
- **Child Accounts per Parent**: Maximum 14 children (teens + kids combined) per parent account
- **Single Accounts**: Maximum 3 single user accounts per hub
- **Child Account Creation**: Teen and kid accounts can only be created when tied to an existing parent account
- **Account Distribution**: Total accounts limited to ensure optimal performance and manageable family structures

### Family Library System

#### Media Sharing Mechanism

**Dual Classification System:** Different logic for uploads vs cloud syncs

**🖥️ User Uploads (Direct to Hub):**
- **Checkbox on Upload**: "Share with Family Library" (default: checked)
- **Immediate Classification**: Files tagged as shared/non-shared during upload
- **User Intent**: Uploader explicitly decides sharing status
- **No Post-Upload Steps**: Eliminates additional management overhead

**📁 Share Folder Management:**
- **Automatic Sharing**: Files placed in `share/` subfolders are automatically marked as shared
- **Organized by Category**: Parent users have `share/kids/`, `share/teens/`, `share/my_media/`
- **Single Users**: Have `share/` with media type subfolders
- **Live Indexing**: Library index updates automatically when files added/removed from share folders
- **Cross-Platform Sync**: Changes sync bidirectionally between hub and cloud

**☁️ Cloud Service Syncs:**
- **Account-Based Classification**: Sharing determined by cloud account designation
- **Family vs Personal Accounts**: 
  - **Family Accounts**: All synced content marked as shared (e.g., family iCloud account)
  - **Personal Accounts**: Content marked as non-shared by default
- **Share Folder Priority**: Files in cloud `share/` folders override account defaults
- **Post-Sync Management**: Admin can change sharing status after sync

**Cloud Account Configuration:**
```json
{
  "cloud_accounts": {
    "family_icloud": {
      "type": "icloud",
      "sharing_default": "shared",
      "credentials": "encoded_credentials"
    },
    "personal_dropbox": {
      "type": "dropbox",
      "sharing_default": "non_shared",
      "credentials": "encoded_credentials"
    }
  }
}
```

**Why Different Approaches:**
- **User Uploads**: Interactive decision-making with clear user intent
- **Cloud Syncs**: Automated classification based on account/folder context
- **Flexibility**: Cloud rules can be overridden by admin post-sync
- **Scalability**: Handles large cloud libraries without manual tagging

#### Admin Management Interface
**Admin gets comprehensive media oversight with dedicated tabs:**

**Shared Media Tab:**
- View all family-shared content across all users
- See which user uploaded each shared file
- Bulk management operations (unshare, delete, reassign)
- Usage analytics and access logs

**Non-Shared Media Tab:**
- Complete visibility into all private user content
- Organized by user account for privacy management
- Ability to promote private files to shared status
- Audit trail of private content access
- Bulk operations for content management

**Admin Controls:**
- **Override Permissions**: Can change any file's sharing status
- **Content Moderation**: Review and manage inappropriate content
- **Storage Management**: Monitor and clean up unused content
- **User Quota Management**: Set and enforce storage limits per user

## 📱 Interface & Access

### Hub Web Interface
- **Local Access**: IP/domain based access
- **Management Tabs**:
  - Family Library (browse & download shared content)
  - Upload (drag-drop, file browser with sharing checkbox)
  - User Management
  - Device Sync Controls
  - Settings (cloud providers, directories)
- **Admin-Only Tabs**:
  - **Shared Media Management**: Complete oversight of all shared content
  - **Non-Shared Media Management**: Private content visibility and controls
  - **System Administration**: User quotas, storage management, audit logs

### Future: Mobile App
- **Player Functionality**: For parents/singles
- **Management Features**: Upload, sync control, settings
- **Cross-Platform**: iOS/Android support

## 🔄 Sync & Transfer Mechanisms

### Intelligent Sync System
The sync system uses the `downloaded_media` structure to track what media should be on each device, enabling efficient incremental syncs and automatic retry of failed downloads.

#### Sync Logic Flow:
1. **Pre-Sync Analysis**: Compare assigned media vs `downloaded_media` to identify missing files
2. **Incremental Download**: Only download files not present in `downloaded_media`
3. **Status Tracking**: Update `sync_status` and `last_sync` timestamps during sync
4. **Retry Mechanism**: Failed downloads are automatically retried on next sync cycle
5. **Verification**: Post-sync verification ensures all files are properly downloaded

#### Sync Comparison Algorithm:
The sync system compares two data sources for ultra-efficient incremental syncs:

**Hub Data (`user_account_media_index`)**: What should be on the device (master assignments)
**Device Data (`users_device_media_index`)**: What's actually downloaded to the device

```python
def get_sync_requirements(hub_assignments, device_current):
    missing_files = {}

    for media_type in ['documents', 'audiobooks', 'ebooks', 'music']:
        assigned = set(hub_assignments.get(media_type, []))
        downloaded = set(device_current.get(media_type, []))
        missing = assigned - downloaded
        if missing:
            missing_files[media_type] = list(missing)

    return missing_files
```

#### Device Media Index Management:
**Recommended: Scan-on-Demand (Better for Resource-Constrained Devices)**

**Why Scan-on-Demand vs Continuous Monitoring:**
- **Battery Life**: Kids speakers and mobile devices have limited power
- **CPU Resources**: Continuous file system monitoring is expensive on low-power devices
- **Storage I/O**: Frequent scanning can wear flash storage
- **Predictable Performance**: Sync operations are scheduled, not continuous

**Scan Command Flow:**
1. **Pre-Sync Trigger**: Hub sends scan command to device before sync comparison
2. **Quick File System Scan**: Device scans media directories (fast operation)
3. **Index Update**: Device updates its `users_device_media_index`
4. **Index Transmission**: Device sends updated index to hub
5. **Comparison & Sync**: Hub compares indexes and initiates selective downloads

**Benefits for Resource-Constrained Devices:**
- **Minimal Background Activity**: No continuous monitoring
- **Efficient Scanning**: Only scans when needed (pre-sync)
- **Battery Optimized**: No persistent background processes
- **Storage Friendly**: Minimal write operations to flash memory

#### Assigned Media Determination:
```python
def get_sync_differences(hub_account_index, device_media_index):
    """
    Compare hub assignments vs device current state for efficient syncing
    """
    differences = {}

    # For parent accounts
    if 'assigned_media' in hub_account_index:
        assigned = hub_account_index['assigned_media']
        downloaded = device_media_index.get('downloaded_media', {})

        for media_type in ['documents', 'audiobooks', 'ebooks', 'music']:
            hub_files = set(assigned.get(media_type, []))
            device_files = set(downloaded.get(media_type, []))
            missing = hub_files - device_files
            extra = device_files - hub_files

            if missing or extra:
                differences[media_type] = {
                    'to_download': list(missing),
                    'to_remove': list(extra)
                }

    # Handle nested teens/kids
    for user_type in ['teens', 'kids']:
        if user_type in hub_account_index:
            for username, user_data in hub_account_index[user_type].items():
                if username in device_media_index.get(user_type, {}):
                    user_diffs = get_sync_differences(user_data, device_media_index[user_type][username])
                    if user_diffs:
                        differences[f"{user_type}.{username}"] = user_diffs

    return differences
```

### Device Sync Behaviors

#### Teen Devices
- **Automated Sync**: Nightly sync (2-4 AM) + manual button sync
- **Smart Scheduling**: Based on `last_sync` timestamp to avoid unnecessary syncs
- **Background Operation**: Syncs while device is charging/idle
- **Progress Tracking**: Real-time sync status updates via hub

#### Kid Devices
- **Manual Only**: Sync initiated by parent via hub web interface or power cycle
- **Radial Dial Sync**: Updates `radial_dial` mapping during sync
- **Minimal Interface**: Simple status indicators (LED colors for sync state)
- **Parent Control**: Parents can trigger sync and monitor progress

#### Parent/Single Devices (App)
- **On-Demand Sync**: Manual sync button in app
- **Selective Sync**: Choose specific media types or individual files
- **Progress Monitoring**: Detailed progress bars and file-by-file status
- **Resume Support**: Continue interrupted syncs from last completed file

### Sync Status States
- **pending**: Sync scheduled but not started
- **in_progress**: Currently downloading files
- **completed**: All assigned media successfully downloaded
- **failed**: Sync encountered errors, will retry on next cycle
- **partial**: Some files downloaded, missing files will retry

### File Transfer Methods
- **Cloud Download**: Hub pulls from cloud providers to local cache
- **USB Transfer**: Direct file copy to hub (future feature)
- **Web Upload**: Browser-based file upload with drag-drop
- **Device Sync**: Wireless transfer from hub cache to devices

### Offline-First Architecture
- **Local Playback Priority**: All media stored locally on devices
- **No Internet Required**: Full functionality without network connection
- **Sync Windows**: Scheduled times when internet/cloud access is available
- **Cache Management**: Automatic cleanup of unassigned media

## 📁 Data Structures

### Family Library
```json
{
    "shared_files": {
        "parent_username": {
            "kids": {
                "audiobooks": ["story1.m4a", "story2.mp3"],
                "documents": ["kids_worksheet.pdf"],
                "ebooks": [],
                "music": ["kids_song.mp3"]
            },
            "teens": {
                "audiobooks": ["teen_book.m4a"],
                "documents": ["school_project.pdf"],
                "ebooks": ["teen_novel.epub"],
                "music": ["teen_playlist.mp3"]
            },
            "my_media": {
                "audiobooks": ["family_story.m4a"],
                "documents": ["family_manual.pdf"],
                "ebooks": ["shared_novel.epub"],
                "music": ["family_playlist.mp3"]
            }
        },
        "single_username": {
            "audiobooks": ["educational_book.mp3"],
            "documents": ["shared_doc.pdf"],
            "ebooks": ["shared_novel.epub"],
            "music": ["shared_album.flac"]
        }
    }
}
```

#### Sharing Mechanism:
- **Share Folder Auto-Detection**: Files in `.hub-server/[username]/share/` subfolders automatically indexed as shared
- **Cloud Sync**: Bidirectional sync ensures share folders match between hub and cloud
- **Live Updates**: Library index updates automatically when files added/removed from share folders
- **Shared Files**: Accessible via Family Library tab by permitted users
- **Admin Oversight**: Can view, promote, or remove any file regardless of sharing status

#### Admin Management Tabs:
**Shared Media Tab:**
- Browse all shared content across users
- See upload source and sharing history
- Bulk operations: unshare, delete, change permissions

**Non-Shared Media Tab:**
- Complete visibility into private user content
- Organized by user for privacy management
- Promote private files to shared status
- Content moderation and cleanup tools
- **Shared Files**: Media selected for sharing remains in user's individual folders
- **File Location**: Shared files are referenced by path in user's folder structure

### User Permissions
```json
{
  "user_types": {
    "admin": {
      "family_library_access": "all",
      "can_manage_users": true,
      "can_manage_content": true,
      "upload_access": true,
      "media_types": ["documents", "audiobooks", "ebooks", "music"]
    },
    "parent": {
      "family_library_access": "all",
      "can_manage_family": true,
      "can_assign_media": true,
      "can_upload": true,
      "media_types": ["documents", "audiobooks", "ebooks", "music"]
    },
    "teen": {
      "family_library_access": ["teens", "kids"],
      "can_upload": true,
      "media_types": ["documents", "audiobooks", "ebooks", "music"]
    },
    "kid": {
      "family_library_access": ["kids"],
      "can_upload": false,
      "media_types": ["audiobooks", "music"]
    },
    "single": {
      "family_library_access": "all",
      "can_upload": true,
      "media_types": ["documents", "audiobooks", "ebooks", "music"]
    }
  },
  "users": {
    "admin": {
      "type": "admin",
      "username": "admin"
    },
    "parent_username": {
      "type": "parent",
      "username": "parent_username",
      "managed_family_members": {
        "teens": {
          "teen_username": {
            "custom_permissions": {
              "family_library_access": ["teens", "kids"],
              "can_upload": false,
              "media_types": ["audiobooks", "music", "ebooks"],
              "daily_screen_time_limit": 120
            },
            "blocked_content": ["inappropriate_song.mp3"]
          }
        },
        "kids": {
          "kid_username": {
            "custom_permissions": {
              "family_library_access": ["kids"],
              "can_upload": false,
              "media_types": ["audiobooks", "music"],
              "daily_screen_time_limit": 60
            }
          }
        }
      }
    },
    "single_username": {
      "type": "single",
      "username": "single_username"
    }
  }
}
```

#### Permission Access Logic:
- **User Type Base Permissions**: Each user type (admin, parent, teen, kid, single) has default capabilities
- **Parent Management Override**: Parents can customize permissions for their individual teens/kids through `managed_family_members`
- **Family Library Access Control**:
  - **Kids**: Default restricted to "kids" folder only
  - **Teens**: Default access to "teens" and "kids" folders (can view sibling content)
  - **Parents**: Full access to manage all family content
  - **Admin**: Complete system oversight
- **Granular Parent Controls**: Parents can customize media types, upload permissions, screen time limits, and block specific content
- **Content Blocking**: Parents can block specific inappropriate content for individual children
- **No Individual User Entries**: Teens and kids are managed entirely through their parent's account - no separate login credentials

### User Account Media Index
```json
{
  "parent_username": {
    "assigned_media": {
      "documents": ["contract.pdf", "resume.docx", "family_manual.pdf"],
      "audiobooks": ["book1.m4a", "book2.mp3", "family_story.m4a"],
      "ebooks": ["novel1.epub", "manual.pdf"],
      "music": ["song1.mp3", "album1.flac", "family_playlist.mp3"]
    },
    "last_updated": "2025-12-06T10:30:00Z",
    "teens": {
      "teen_username": {
        "assigned_media": {
          "documents": ["school_notes.pdf", "project.docx"],
          "audiobooks": ["book1.m4a", "educational_book.mp3"],
          "ebooks": ["book1.epub"],
          "music": ["music1.mp3", "shared_album.flac"]
        },
        "upload_enabled": true,
        "family_library_access": true
      }
    },
    "kids": {
      "kid_username": {
        "assigned_media": {
          "audiobooks": ["story1.m4a", "story2.mp3"],
          "music": ["song1.mp3", "song2.mp3"]
        },
        "radial_dial_assignments": {
          "0": "story1.m4a",
          "1": "story2.mp3",
          "2": "song1.mp3",
          "3": "song2.mp3",
          "4": null,
          "5": null,
          "6": null,
          "7": null,
          "8": null,
          "9": null
        }
      }
    }
  },
  "single_username": {
    "assigned_media": {
      "documents": ["work_presentation.pdf", "tax_forms.pdf", "shared_doc.pdf"],
      "audiobooks": ["mystery_novel.m4a", "biography.mp3"],
      "ebooks": ["tech_manual.epub", "cookbook.pdf"],
      "music": ["jazz_album.flac", "classical_symphony.mp3"]
    },
    "last_updated": "2025-12-06T18:45:00Z"
  }
}
```

#### Hub-Based Index Logic:
- **Assigned Media**: Complete list of media each user account should have access to
- **Radial Dial Assignments**: Pre-configured media mappings for kid devices
- **Last Updated**: Timestamp when assignments were last modified
- **Stored on Hub**: Master reference for all user media assignments

### Users Device Media Index
```json
{
  "parent_username": {
    "downloaded_media": {
      "documents": ["contract.pdf", "resume.docx"],
      "audiobooks": ["book1.m4a", "book2.mp3"],
      "ebooks": ["novel1.epub", "manual.pdf"],
      "music": ["song1.mp3", "album1.flac"]
    },
    "last_sync": "2025-12-06T10:30:00Z",
    "sync_status": "completed",
    "teens": {
      "teen_username": {
        "downloaded_media": {
          "documents": ["school_notes.pdf", "project.docx"],
          "audiobooks": ["book1.m4a"],
          "ebooks": ["book1.epub"],
          "music": ["music1.mp3"]
        },
        "last_sync": "2025-12-06T22:00:00Z",
        "sync_status": "completed",
        "upload_enabled": true,
        "family_library_access": true
      }
    },
    "kids": {
      "kid_username": {
        "downloaded_media": {
          "audiobooks": ["story1.m4a", "story2.mp3"],
          "music": ["song1.mp3", "song2.mp3"]
        },
        "last_sync": "2025-12-05T20:00:00Z",
        "sync_status": "completed",
        "radial_dial": {
          "0": "path/to/story1.m4a",
          "1": "path/to/story2.mp3",
          "2": "path/to/song1.mp3",
          "3": "path/to/song2.mp3",
          "4": null,
          "5": null,
          "6": null,
          "7": null,
          "8": null,
          "9": null
        }
      }
    }
  },
  "single_username": {
    "downloaded_media": {
      "documents": ["work_presentation.pdf", "tax_forms.pdf"],
      "audiobooks": ["mystery_novel.m4a", "biography.mp3"],
      "ebooks": ["tech_manual.epub", "cookbook.pdf"],
      "music": ["jazz_album.flac", "classical_symphony.mp3"]
    },
    "last_sync": "2025-12-06T18:45:00Z",
    "sync_status": "completed"
  }
}
```

## 🛠️ Development Phases

### Phase 1: Multi-Cloud Foundation
- Implement Dropbox API integration
- Create cloud provider abstraction layer
- Migrate from PyiCloud to official APIs

### Phase 2: Local Caching System
- Implement robust local storage caching
- Add family library structure
- Create upload/download management

### Phase 3: Hub Architecture
- Set up hub device functionality
- Implement local network access
- Create web management interface

### Phase 4: Player Devices
- Develop teen device software/hardware
- Create kid device interface
- Implement device sync protocols

### Phase 5: Advanced Features
- Mobile app development
- USB transfer support
- Advanced permission management
- Cross-device media sharing

## 🎵 Media Management Features

### Upload System
- **Drag & Drop**: Browser-based file upload
- **Batch Upload**: Multiple file selection
- **Metadata Extraction**: Automatic tagging and categorization
- **Sharing Decision**: "Share with Family Library" checkbox (default: enabled)
- **Immediate Classification**: Files tagged as shared/non-shared during upload process
- **User Feedback**: Clear indication of sharing status after upload
- **Bulk Sharing Control**: Option to set sharing preference for batch uploads

### Playback & Sync
- **Offline-First**: Local playback priority
- **Smart Sync**: Only sync assigned/changed content
- **Resume Support**: Remember playback position
- **Quality Options**: Bitrate/format selection

## 🔐 Security & Permissions

### Access Levels
- **Admin**: System-wide access
- **Host/Parent**: Family management
- **Teen**: Controlled access
- **Kid**: Minimal, curated access

### Data Protection
- **Local Encryption**: Sensitive files
- **Network Security**: Local network only
- **Permission Validation**: Strict access controls
- **Audit Logging**: Track all access

## 📊 Future Enhancements

- **AI Recommendations**: Smart media suggestions
- **Voice Control**: Integration with smart assistants
- **Multi-Room Audio**: Synchronized playback
- **Backup Systems**: Automatic cloud backups
- **Analytics**: Usage statistics and insights

---

*This roadmap represents the comprehensive vision for evolving the iCloud-Server into a full-featured family media ecosystem.*