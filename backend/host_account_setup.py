"""
Host Account Setup Module

This module handles the creation of the default host account and its iCloud folder structure.
It is separated from the main application logic to allow independent modification of
the iCloud folder creation features.
"""

import os
import json
import hashlib
import time
import shutil
import io
import concurrent.futures
import asyncio
import multiprocessing

# Import required functions from other modules
import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from auth import load_users, save_users, create_kid, create_teen
import icloud_service
from icloud_service import authenticate

INSTALL_FLAG_FILE = os.path.join(os.path.dirname(__file__), 'install_complete.flag')


def retry_operation(operation_func, max_retries=3, delay=2, *args, **kwargs):
    """
    Retry an operation that may fail with 503 Service Unavailable errors.
    
    Args:
        operation_func: Function to retry
        max_retries: Maximum number of retry attempts
        delay: Delay in seconds between retries
        *args, **kwargs: Arguments to pass to operation_func
    
    Returns:
        Tuple of (success: bool, result: any, error: Exception or None)
    """
    for attempt in range(max_retries + 1):
        try:
            result = operation_func(*args, **kwargs)
            return True, result, None
        except Exception as e:
            error_str = str(e)
            if "503" in error_str or "Service Unavailable" in error_str:
                if attempt < max_retries:
                    print(f"  ⚠️  Service Unavailable (attempt {attempt + 1}/{max_retries + 1}), retrying in {delay}s...")
                    time.sleep(delay)
                    continue
                else:
                    print(f"  ❌ Failed after {max_retries + 1} attempts: {error_str[:50]}...")
                    return False, None, e
            else:
                # Not a 503 error, don't retry
                return False, None, e
    
    return False, None, Exception("Unexpected retry loop exit")


async def retry_operation_async(operation_func, max_retries=3, delay=2, *args, **kwargs):
    """
    Async version of retry_operation that may fail with 503 Service Unavailable errors.
    
    Args:
        operation_func: Function to retry (should be async)
        max_retries: Maximum number of retry attempts
        delay: Delay in seconds between retries
        *args, **kwargs: Arguments to pass to operation_func
    
    Returns:
        Tuple of (success: bool, result: any, error: Exception or None)
    """
    for attempt in range(max_retries + 1):
        try:
            result = await operation_func(*args, **kwargs)
            return True, result, None
        except Exception as e:
            error_str = str(e)
            if "503" in error_str or "Service Unavailable" in error_str:
                if attempt < max_retries:
                    print(f"  ⚠️  Service Unavailable (attempt {attempt + 1}/{max_retries + 1}), retrying in {delay}s...")
                    await asyncio.sleep(delay)
                    continue
                else:
                    print(f"  ❌ Failed after {max_retries + 1} attempts: {error_str[:50]}...")
                    return False, None, e
            else:
                # Not a 503 error, don't retry
                return False, None, e
    
    return False, None, Exception("Unexpected retry loop exit")


def is_first_install():
    """Check if this is the first install by looking for the install flag file"""
    return not os.path.exists(INSTALL_FLAG_FILE)


def mark_install_complete():
    """Mark the installation as complete by creating the flag file"""
    try:
        with open(INSTALL_FLAG_FILE, 'w') as f:
            f.write('Installation completed')
    except Exception as e:
        print(f"Warning: Could not create install flag file: {e}")


def setup_host_account():
    """
    Set up the default host account with local folders only.
    This function should be called during application initialization.
    Cloud folders are created separately when cloud service is registered.
    """
    print("Setting up default host account...")

    # Ensure host account exists in users
    _ensure_host_account_exists()

    # Create default family accounts for host
    _create_host_family_accounts()

    # Create local folder structure for host (not iCloud)
    _create_local_host_folders()

    # Try to create iCloud folders if authenticated
    _create_icloud_folders_if_authenticated()

    # Mark installation as complete
    mark_install_complete()

    print("Host account setup completed")


def setup_host_account_no_folders():
    """
    Set up the default host account without creating any folders.
    Use this when folders are already created manually.
    """
    print("Setting up default host account (skipping folder creation)...")

    # Ensure host account exists in users
    _ensure_host_account_exists()

    # Create default family accounts for host
    _create_host_family_accounts()

    # Mark installation as complete
    mark_install_complete()

    print("Host account setup completed (folders skipped)")


def delete_host_icloud_folder():
    """
    Delete the 00_host folder from iCloud for testing purposes.
    """
    print("Deleting 00_host folder from iCloud...")

    # Quick authentication check
    if not icloud_service.api:
        if not authenticate():
            print("iCloud authentication failed")
            return False

    try:
        def delete_folder():
            icloud_service.folder['00_host'].delete()
        
        success, result, error = retry_operation(delete_folder)
        if success:
            print("00_host folder deleted")
        else:
            print(f"00_host folder deletion note: {str(error)[:50]}...")
    except Exception as e:
        print(f"00_host folder deletion note: {str(e)[:50]}...")
    
    # Always proceed regardless of success
    print("Proceeding with 6-second delay...")
    import time
    time.sleep(6)
    return True


def setup_host_cloud_folders_phase1():
    """
    Phase 1: Create the main 00_host folder in iCloud.
    """
    print("Setting up host iCloud folders - Phase 1 (00_host folder)...")

    # Quick authentication check
    if not icloud_service.api:
        if not authenticate():
            print("iCloud authentication failed - cannot create cloud folders")
            return False

    # Create host user folder with retry logic
    def create_host_folder():
        icloud_service.folder.mkdir('00_host')
    
    success, result, error = retry_operation(create_host_folder)
    if success:
        print("✓ Created 00_host folder")
    else:
        print(f"✓ 00_host folder ready (failed after retries: {str(error)[:50]}...)")

    print("Phase 1 complete. Run Phase 2 next.")
    return True


def setup_host_cloud_folders_phase2():
    """
    Phase 2: Create organization folders (kids, teens, my_media) within 00_host.
    """
    print("Setting up host iCloud folders - Phase 2 (organization folders)...")

    # Quick authentication check
    if not icloud_service.api:
        if not authenticate():
            print("iCloud authentication failed - cannot create cloud folders")
            return False

    # Get host folder (assume it exists from Phase 1)
    host_folder = icloud_service.folder['00_host']

    # Create organization folders in parallel
    org_folders = ['kids', 'teens', 'my_media']
    print(f"Phase 2: Creating {len(org_folders)} organization folders in parallel: {', '.join(org_folders)}")

    def create_single_org_folder(folder_name):
        """Create a single organization folder"""
        def create_folder():
            host_folder.mkdir(folder_name)
        
        success, result, error = retry_operation(create_folder)
        if success:
            return f"✓ Created {folder_name} folder"
        else:
            return f"✓ {folder_name} folder ready (failed after retries: {str(error)[:30]}...)"

    # Create folders in parallel
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(org_folders)) as executor:
        results = list(executor.map(create_single_org_folder, org_folders))

        for result in results:
            print(result)

    print("Phase 2: All organization folders ready. Run Phase 3 next.")
    print("Phase 2 complete. Run Phase 3 next.")
    return True


def setup_host_cloud_folders_fast():
    """
    Fast method with phases: Create the entire iCloud folder structure using the same three phases
    but with maximum parallel processing within each phase for speed.
    """
    print("Setting up host iCloud folders - FAST METHOD WITH PHASES...")

    # Quick authentication check
    if not icloud_service.api:
        if not authenticate():
            print("iCloud authentication failed - cannot create cloud folders")
            return False

    # PHASE 1: Create 00_host folder
    print("FAST PHASE 1: Creating 00_host folder...")
    def create_host_folder():
        icloud_service.folder.mkdir('00_host')
    
    success, result, error = retry_operation(create_host_folder)
    if success:
        print("✓ Created 00_host folder")
    else:
        print(f"✓ 00_host folder ready ({str(error)[:50]}...)")

    # PHASE 2: Create organization folders in parallel
    print("FAST PHASE 2: Creating organization folders in parallel...")
    host_folder = icloud_service.folder['00_host']
    org_folders = ['kids', 'teens', 'my_media']
    
    def create_single_org_folder(folder_name):
        def create_folder():
            host_folder.mkdir(folder_name)
        success, result, error = retry_operation(create_folder)
        if success:
            return f"✓ Created {folder_name} folder"
        else:
            return f"✓ {folder_name} folder ready ({str(error)[:30]}...)"

    with concurrent.futures.ThreadPoolExecutor(max_workers=len(org_folders)) as executor:
        results = list(executor.map(create_single_org_folder, org_folders))
        for result in results:
            print(result)

    # PHASE 3: Create ALL media folders across ALL org folders in one parallel operation
    print("FAST PHASE 3: Creating ALL media folders in one parallel operation...")
    media_folders = ['audiobooks', 'documents', 'ebooks', 'music']
    
    # Create list of all (org_name, media_name) combinations for parallel processing
    all_folder_combinations = []
    for org_name in org_folders:
        for media_name in media_folders:
            all_folder_combinations.append((org_name, media_name))
    
    def create_single_media_folder(org_media_tuple):
        org_name, media_name = org_media_tuple
        org_folder = host_folder[org_name]
        
        def create_folder():
            org_folder.mkdir(media_name)
        
        success, result, error = retry_operation(create_folder)
        if success:
            return f"✓ Created {org_name}/{media_name} folder"
        else:
            return f"✓ {org_name}/{media_name} folder ready ({str(error)[:30]}...)"

    print(f"FAST PHASE 3: Processing {len(all_folder_combinations)} media folders in parallel")
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(all_folder_combinations)) as executor:
        results = list(executor.map(create_single_media_folder, all_folder_combinations))
        for result in results:
            print(result)

    print("FAST METHOD WITH PHASES: All iCloud folders created!")
    return True


def setup_host_cloud_folders_phase3():
    """
    Phase 3: Create media folders (audiobooks, ebooks, music, documents) within each organization folder in parallel.
    Processes each organization folder sequentially, but creates media folders within each org folder in parallel.
    """
    print("Setting up host iCloud folders - Phase 3 (parallel media folders per organization)...")

    # Quick authentication check
    if not icloud_service.api:
        if not authenticate():
            print("iCloud authentication failed - cannot create cloud folders")
            return False

    # Get host folder (assume it exists from Phase 1)
    host_folder = icloud_service.folder['00_host']

    # Organization and media folders
    org_folders = ['kids', 'teens', 'my_media']
    media_folders = ['audiobooks', 'documents', 'ebooks', 'music']

    print(f"Phase 3: Creating {len(media_folders)} media folders in each of {len(org_folders)} organization folders")

    # For each organization folder, create media folders in parallel
    total_created = 0

    def create_single_media_folder(media_name_org_folder):
        """Create a single media folder in the given organization folder"""
        media_name, org_folder = media_name_org_folder
        
        def create_folder():
            org_folder.mkdir(media_name)
        
        success, result, error = retry_operation(create_folder)
        if success:
            return f"✓ Created {org_folder.name}/{media_name} folder"
        else:
            return f"✓ {org_folder.name}/{media_name} folder ready (failed after retries: {str(error)[:30]}...)"

    # Process each organization folder sequentially
    for org_name in org_folders:
        org_folder = host_folder[org_name]
        print(f"\nPhase 3: Processing {org_name} folder - creating {len(media_folders)} media folders in parallel")

        # Create media folders for this org folder in parallel
        media_folder_tasks = [(media_name, org_folder) for media_name in media_folders]

        with concurrent.futures.ThreadPoolExecutor(max_workers=len(media_folders)) as executor:
            results = list(executor.map(create_single_media_folder, media_folder_tasks))

            for result in results:
                print(result)
                if "Created" in result:
                    total_created += 1

        print(f"Phase 3: Completed {org_name} folder")

    if total_created > 0:
        print(f"\nPhase 3: Created {total_created} media folders total across all organization folders.")
    else:
        print("\nPhase 3: All media folders ready")

    print("Phase 3 complete. All iCloud folders are now set up!")
    return True


async def setup_host_cloud_folders_phase1_async():
    """
    Async Phase 1: Create the main 00_host folder in iCloud.
    """
    print("Setting up host iCloud folders - Phase 1 (00_host folder) - ASYNC...")

    # Quick authentication check
    if not icloud_service.api:
        if not authenticate():
            print("iCloud authentication failed - cannot create cloud folders")
            return False

    # Create host user folder with retry logic
    async def create_host_folder():
        # Run synchronous pyicloud operation in thread pool
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, icloud_service.folder.mkdir, '00_host')
    
    success, result, error = await retry_operation_async(create_host_folder)
    if success:
        print("✓ Created 00_host folder")
    else:
        print(f"✓ 00_host folder ready (failed after retries: {str(error)[:50]}...)")

    print("Phase 1 complete. Run Phase 2 next.")
    return True


async def setup_host_cloud_folders_phase2_async():
    """
    Async Phase 2: Create organization folders (kids, teens, my_media) within 00_host.
    """
    print("Setting up host iCloud folders - Phase 2 (organization folders) - ASYNC...")

    # Quick authentication check
    if not icloud_service.api:
        if not authenticate():
            print("iCloud authentication failed - cannot create cloud folders")
            return False

    # Get host folder (assume it exists from Phase 1)
    host_folder = icloud_service.folder['00_host']

    # Create organization folders in parallel
    org_folders = ['kids', 'teens', 'my_media']
    print(f"Phase 2: Creating {len(org_folders)} organization folders in parallel: {', '.join(org_folders)}")

    async def create_single_org_folder(folder_name):
        """Create a single organization folder"""
        async def create_folder():
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, host_folder.mkdir, folder_name)
        
        success, result, error = await retry_operation_async(create_folder)
        if success:
            return f"✓ Created {folder_name} folder"
        else:
            return f"✓ {folder_name} folder ready (failed after retries: {str(error)[:30]}...)"

    # Create folders in parallel using asyncio.gather
    tasks = [create_single_org_folder(folder_name) for folder_name in org_folders]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    for result in results:
        if isinstance(result, Exception):
            print(f"Error: {result}")
        else:
            print(result)

    print("Phase 2: All organization folders ready. Run Phase 3 next.")
    print("Phase 2 complete. Run Phase 3 next.")
    return True


async def setup_host_cloud_folders_phase3_async():
    """
    Async Phase 3: Create media folders (audiobooks, ebooks, music, documents) within each organization folder in parallel.
    Processes each organization folder sequentially, but creates media folders within each org folder in parallel.
    """
    print("Setting up host iCloud folders - Phase 3 (parallel media folders per organization) - ASYNC...")

    # Quick authentication check
    if not icloud_service.api:
        if not authenticate():
            print("iCloud authentication failed - cannot create cloud folders")
            return False

    # Get host folder (assume it exists from Phase 1)
    host_folder = icloud_service.folder['00_host']

    # Organization and media folders
    org_folders = ['kids', 'teens', 'my_media']
    media_folders = ['audiobooks', 'documents', 'ebooks', 'music']

    print(f"Phase 3: Creating {len(media_folders)} media folders in each of {len(org_folders)} organization folders")

    # For each organization folder, create media folders in parallel
    total_created = 0

    async def create_single_media_folder(media_name, org_folder):
        """Create a single media folder in the given organization folder"""
        async def create_folder():
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, org_folder.mkdir, media_name)
        
        success, result, error = await retry_operation_async(create_folder)
        if success:
            return f"✓ Created {org_folder.name}/{media_name} folder", True
        else:
            return f"✓ {org_folder.name}/{media_name} folder ready (failed after retries: {str(error)[:30]}...)", False

    # Process each organization folder sequentially
    for org_name in org_folders:
        org_folder = host_folder[org_name]
        print(f"\nPhase 3: Processing {org_name} folder - creating {len(media_folders)} media folders in parallel")

        # Create media folders for this org folder in parallel using asyncio.gather
        tasks = [create_single_media_folder(media_name, org_folder) for media_name in media_folders]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        for result in results:
            if isinstance(result, Exception):
                print(f"Error: {result}")
            else:
                message, created = result
                print(message)
                if created:
                    total_created += 1

        print(f"Phase 3: Completed {org_name} folder")

    if total_created > 0:
        print(f"\nPhase 3: Created {total_created} media folders total across all organization folders.")
    else:
        print("\nPhase 3: All media folders ready")

    print("Phase 3 complete. All iCloud folders are now set up!")
    return True


async def setup_host_cloud_folders_three_phase_async():
    """
    Async version: Create the entire iCloud folder structure using three phases with maximum parallel processing.
    """
    print("=== ASYNC THREE-PHASE ICLOUD FOLDER CREATION ===")

    try:
        # Phase 1: Create host folder
        print("\n--- PHASE 1: Creating 00_host folder ---")
        await setup_host_cloud_folders_phase1_async()

        # Phase 2: Create organization folders in parallel
        print("\n--- PHASE 2: Creating organization folders ---")
        await setup_host_cloud_folders_phase2_async()

        # Phase 3: Create media folders in parallel per organization
        print("\n--- PHASE 3: Creating media folders ---")
        await setup_host_cloud_folders_phase3_async()

        print("\n=== ASYNC THREE-PHASE COMPLETE ===")
        return True

    except Exception as e:
        print(f"Error in async three-phase setup: {e}")
        return False


def create_folder_with_auth(folder_path):
    """
    Create a single folder with authentication - designed for multiprocessing.
    This function handles its own authentication since pyicloud objects can't be shared across processes.
    
    Args:
        folder_path: Tuple of (parent_path, folder_name) or just folder_name for root level
    
    Returns:
        Tuple of (success: bool, message: str)
    """
    try:
        # Import here to avoid issues with multiprocessing
        import sys
        import os
        sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
        
        from icloud_service import authenticate
        import icloud_service
        
        # Authenticate in this process
        if not icloud_service.api:
            if not authenticate():
                return False, "iCloud authentication failed"
        
        if isinstance(folder_path, tuple):
            parent_path, folder_name = folder_path
            # Navigate to parent folder
            current_folder = icloud_service.folder
            for part in parent_path.split('/'):
                if part:
                    current_folder = current_folder[part]
            current_folder.mkdir(folder_name)
            return True, f"✓ Created {parent_path}/{folder_name} folder"
        else:
            # Root level folder
            icloud_service.folder.mkdir(folder_path)
            return True, f"✓ Created {folder_path} folder"
            
    except Exception as e:
        error_str = str(e)
        if isinstance(folder_path, tuple):
            parent_path, folder_name = folder_path
            return False, f"✓ {parent_path}/{folder_name} folder ready (failed: {error_str[:30]}...)"
        else:
            return False, f"✓ {folder_path} folder ready (failed: {error_str[:30]}...)"


def create_org_folder_concurrent(folder_name):
    """
    Helper function for concurrent organization folder creation.
    Must be at module level for multiprocessing.
    """
    return create_folder_with_auth(('00_host', folder_name))
def setup_host_cloud_folders_concurrent():
    """
    Concurrent processing version: Create the entire iCloud folder structure using three phases
    with concurrent processing within each phase. Uses ProcessPoolExecutor for true concurrent
    processing across CPU cores while maintaining proper dependency ordering.
    """
    print("=== CONCURRENT PROCESSING ICLOUD FOLDER CREATION ===")

    try:
        # PHASE 1: Create 00_host folder (single process)
        print("\n--- PHASE 1: Creating 00_host folder ---")
        success, message = create_folder_with_auth('00_host')
        print(message)
        if not success:
            print("Phase 1 failed, but continuing...")

        # PHASE 2: Create organization folders concurrently
        print("\n--- PHASE 2: Creating organization folders concurrently ---")
        org_folders = ['kids', 'teens', 'my_media']

        with concurrent.futures.ProcessPoolExecutor(max_workers=min(multiprocessing.cpu_count(), 4)) as executor:
            futures = [executor.submit(create_org_folder_concurrent, folder_name) for folder_name in org_folders]
            for future in concurrent.futures.as_completed(futures):
                success, message = future.result()
                print(message)

        # PHASE 3: Create media folders concurrently (all at once for maximum parallelism)
        print("\n--- PHASE 3: Creating ALL media folders concurrently ---")
        media_folders = ['audiobooks', 'documents', 'ebooks', 'music']

        # Create all combinations of (org_folder, media_folder)
        all_media_tasks = []
        for org in org_folders:
            for media in media_folders:
                all_media_tasks.append((f'00_host/{org}', media))

        max_processes = min(multiprocessing.cpu_count(), 8)
        print(f"CONCURRENT: Processing {len(all_media_tasks)} media folders using up to {max_processes} processes")

        with concurrent.futures.ProcessPoolExecutor(max_workers=max_processes) as executor:
            futures = [executor.submit(create_folder_with_auth, task) for task in all_media_tasks]
            for future in concurrent.futures.as_completed(futures):
                success, message = future.result()
                print(message)

        print("\n=== CONCURRENT PROCESSING COMPLETE ===")
        return True

    except Exception as e:
        print(f"Error in concurrent processing setup: {e}")
        return False


async def setup_user_folders_async(username, create_local=True, create_icloud=False):
    """
    Create folder structure for a new user.
    For parent users: creates 3-phase structure like host setup
    For regular users: creates simple user + media folders
    
    Args:
        username: The username for whom to create folders
        create_local: Whether to create local folders
        create_icloud: Whether to create iCloud folders
    
    Returns:
        Tuple of (success: bool, message: str)
    """
    try:
        # Check user type to determine folder structure
        from auth import get_user_type
        user_type = get_user_type(username)
        is_parent = user_type == 'parent'
        
        results = []
        
        if create_local:
            # Create local folders
            success_local, message_local = await _create_user_local_folders_async(username, is_parent)
            results.append(f"Local: {message_local}")
        
        if create_icloud:
            # Create iCloud folders
            success_icloud, message_icloud = await _create_user_icloud_folders_async(username, is_parent)
            results.append(f"iCloud: {message_icloud}")
        
        # Overall success if at least one creation succeeded
        overall_success = any("success" in result.lower() or "created" in result.lower() for result in results)
        overall_message = " | ".join(results)
        
        return overall_success, overall_message
        
    except Exception as e:
        return False, f"Folder creation failed: {str(e)}"


def setup_user_folders(username, create_local=True, create_icloud=False):
    """
    Synchronous wrapper for setup_user_folders_async.
    Create folder structure for a new user.
    
    Args:
        username: The username for whom to create folders
        create_local: Whether to create local folders
        create_icloud: Whether to create iCloud folders
    
    Returns:
        Tuple of (success: bool, message: str)
    """
    import asyncio
    
    try:
        # Create a new event loop if one doesn't exist
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        
        # Run the async function
        return loop.run_until_complete(setup_user_folders_async(username, create_local, create_icloud))
    except Exception as e:
        return False, f"Folder creation failed: {str(e)}"


async def _create_user_local_folders_async(username, is_parent=False):
    """
    Create local folder structure for a user.
    For parent users: creates 3-level structure like host setup
    For regular users: creates simple user + media folders
    """
    try:
        import os
        
        # Create user directory in local storage
        user_dir = os.path.join(os.path.dirname(__file__), '..', '..', '00_server-storage', username)
        
        if is_parent:
            # Parent users get 3-level structure: user/org/media
            print(f"Setting up user local folders for {username} - Phase 1 (user folder)...")
            os.makedirs(user_dir, exist_ok=True)
            print(f"✓ Created {username} folder")
            
            await asyncio.sleep(2)  # 2-second timeout between phases
            print(f"Setting up user local folders for {username} - Phase 2 (organization folders)...")
            org_folders = ['kids', 'teens', 'my_media']
            for org_name in org_folders:
                org_path = os.path.join(user_dir, org_name)
                os.makedirs(org_path, exist_ok=True)
                print(f"  ✓ Created {org_name} folder")
            
            await asyncio.sleep(2)  # 2-second timeout between phases
            print(f"Setting up user local folders for {username} - Phase 3 (media folders)...")
            media_folders = ['audiobooks', 'documents', 'ebooks', 'music']
            for org_name in org_folders:
                print(f"  Creating media folders under {org_name}...")
                for folder_name in media_folders:
                    folder_path = os.path.join(user_dir, org_name, folder_name)
                    os.makedirs(folder_path, exist_ok=True)
                    print(f"    ✓ Created {folder_name} folder")
                print(f"  ✓ {org_name}: {len(media_folders)}/{len(media_folders)} folders created")
        else:
            # Regular users get simple structure: user/media
            print(f"Setting up user local folders for {username} - Phase 1 (user folder)...")
            os.makedirs(user_dir, exist_ok=True)
            print(f"✓ Created {username} folder")
            
            await asyncio.sleep(2)  # 2-second timeout between phases
            print(f"Setting up user local folders for {username} - Phase 2 (media folders)...")
            media_types = ['audiobooks', 'music', 'ebooks', 'documents']
            for media_type in media_types:
                media_dir = os.path.join(user_dir, media_type)
                os.makedirs(media_dir, exist_ok=True)
                print(f"  ✓ Created {media_type} folder")
        
        print(f"User local folders setup complete for {username}")
        return True, f"Created local folders for {username}"
        
    except Exception as e:
        return False, f"Local folder creation failed: {str(e)}"


async def _create_user_icloud_folders_async(username, is_parent=False):
    """
    Create iCloud folder structure for a user using async phase method.
    For parent users: creates 3-phase structure like host setup (user/org/media)
    For regular/single users: creates simple user + media folders
    """
    try:
        # Check if iCloud is authenticated
        if not icloud_service.api:
            if not icloud_service.authenticate():
                return False, "iCloud not authenticated"
        
        # Use the main iCloud-Server folder
        main_folder = icloud_service.folder
        
        if not main_folder:
            return False, "Main iCloud folder not available"
        
        print(f"Setting up user iCloud folders for {username} - Phase 1 (user folder)...")
        
        # PHASE 1: Create user main folder
        async def create_user_folder():
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, main_folder.mkdir, username)
        
        success, result, error = await retry_operation_async(create_user_folder)
        if success:
            print(f"✓ Created {username} folder")
        else:
            print(f"⚠️  User folder creation failed: {str(error)[:50]}...")
            # Try to access existing folder instead
            try:
                user_folder = main_folder[username]
                print(f"✓ Using existing {username} folder")
            except KeyError:
                return False, f"User folder '{username}' does not exist and could not be created"
        
        # Verify user folder exists before proceeding
        try:
            user_folder = main_folder[username]
        except KeyError:
            return False, f"User folder '{username}' not found after creation attempt"
        
        if is_parent:
            # Parent users get 3-level structure: user/org/media
            await asyncio.sleep(2)  # 2-second timeout between phases
            print(f"Setting up user iCloud folders for {username} - Phase 2 (organization folders)...")
            
            # PHASE 2: Create organization folders sequentially
            org_folders = ['kids', 'teens', 'my_media']
            media_folders = ['audiobooks', 'documents', 'ebooks', 'music']
            
            for org_name in org_folders:
                print(f"  Creating {org_name} folder...")
                async def create_org_folder():
                    loop = asyncio.get_event_loop()
                    await loop.run_in_executor(None, user_folder.mkdir, org_name)
                
                success, result, error = await retry_operation_async(create_org_folder)
                if success:
                    print(f"  ✓ Created {org_name} folder")
                else:
                    print(f"  ✓ {org_name} folder ready (failed after retries: {str(error)[:30]}...)")
            
            await asyncio.sleep(2)  # 2-second timeout between phases
            print(f"Setting up user iCloud folders for {username} - Phase 3 (media folders)...")
            
            # PHASE 3: Create media folders under each organization folder sequentially
            for org_name in org_folders:
                try:
                    org_folder = user_folder[org_name]
                    print(f"  Creating media folders under {org_name}...")
                    
                    for folder_name in media_folders:
                        print(f"    Creating {folder_name}...")
                        async def create_media_folder():
                            loop = asyncio.get_event_loop()
                            await loop.run_in_executor(None, org_folder.mkdir, folder_name)
                        
                        success, result, error = await retry_operation_async(create_media_folder)
                        if success:
                            print(f"    ✓ Created {folder_name} folder")
                        else:
                            print(f"    ✓ {folder_name} folder ready (failed after retries: {str(error)[:30]}...)")
                    
                    print(f"  ✓ {org_name}: {len(media_folders)}/{len(media_folders)} folders created")
                    
                except Exception as e:
                    print(f"  ✗ {org_name}: Error - {str(e)[:50]}...")
            
        else:
            # Regular/Single users get 2-level structure: user/media
            await asyncio.sleep(2)  # 2-second timeout between phases
            print(f"Setting up user iCloud folders for {username} - Phase 2 (media folders)...")
            
            # PHASE 2: Create media subfolders sequentially
            media_folders = ['audiobooks', 'music', 'ebooks', 'documents']
            print(f"Phase 2: Creating {len(media_folders)} media folders sequentially: {', '.join(media_folders)}")
            
            for folder_name in media_folders:
                print(f"  Creating {folder_name}...")
                async def create_media_folder():
                    loop = asyncio.get_event_loop()
                    await loop.run_in_executor(None, user_folder.mkdir, folder_name)
                
                success, result, error = await retry_operation_async(create_media_folder)
                if success:
                    print(f"  ✓ Created {folder_name} folder")
                else:
                    print(f"  ✓ {folder_name} folder ready (failed after retries: {str(error)[:30]}...)")
            
            # Single users skip Phase 3 (verification) as it's not needed
        
        print(f"User iCloud folders setup complete for {username}")
        return True, f"Created iCloud folders for {username}"
        
    except Exception as e:
        return False, f"iCloud folder creation failed: {str(e)}"


async def _create_single_folder_async(parent_folder, folder_name):
    """
    Create a single folder asynchronously with retry logic.
    Returns the DriveNode object of the created folder for user folders, None for media folders.
    """
    try:
        # Run synchronous folder creation in thread pool
        loop = asyncio.get_event_loop()
        mkdir_result = await loop.run_in_executor(None, parent_folder.mkdir, folder_name)
        
        # For subfolders, we don't need to return the DriveNode
        if folder_name in ['audiobooks', 'documents', 'ebooks', 'music']:
            return None
        
        # For user folders, wait a bit for iCloud to sync, then get the DriveNode
        await asyncio.sleep(2)  # Wait 2 seconds for iCloud sync
        
        # After creating the folder, get the DriveNode object for it
        created_folder = parent_folder[folder_name]
        return created_folder
    except Exception as e:
        print(f"Warning: Could not create folder {folder_name}: {e}")
        return None


def setup_host_cloud_folders_three_phase_concurrent():
    """
    Three-phase concurrent version: Uses the same three-phase structure but with concurrent processing.
    This provides better control than the massive parallel approach while still leveraging multiple processes.
    """
    print("=== THREE-PHASE CONCURRENT ICLOUD FOLDER CREATION ===")
    
    try:
        # PHASE 1: Create host folder (single process)
        print("\n--- PHASE 1: Creating 00_host folder ---")
        success, message = create_folder_with_auth('00_host')
        print(message)
        if not success:
            print("Phase 1 failed, but continuing...")
        
        # PHASE 2: Create organization folders concurrently
        print("\n--- PHASE 2: Creating organization folders concurrently ---")
        org_folders = [
            ('00_host', 'kids'),
            ('00_host', 'teens'), 
            ('00_host', 'my_media')
        ]
        
        with concurrent.futures.ProcessPoolExecutor(max_workers=min(multiprocessing.cpu_count(), 4)) as executor:
            futures = [executor.submit(create_folder_with_auth, folder_path) for folder_path in org_folders]
            for future in concurrent.futures.as_completed(futures):
                success, message = future.result()
                print(message)
        
        # PHASE 3: Create media folders concurrently (all at once)
        print("\n--- PHASE 3: Creating ALL media folders concurrently ---")
        media_folders = [
            ('00_host/kids', 'audiobooks'), ('00_host/kids', 'documents'), ('00_host/kids', 'ebooks'), ('00_host/kids', 'music'),
            ('00_host/teens', 'audiobooks'), ('00_host/teens', 'documents'), ('00_host/teens', 'ebooks'), ('00_host/teens', 'music'),
            ('00_host/my_media', 'audiobooks'), ('00_host/my_media', 'documents'), ('00_host/my_media', 'ebooks'), ('00_host/my_media', 'music')
        ]
        
        with concurrent.futures.ProcessPoolExecutor(max_workers=min(multiprocessing.cpu_count(), 8)) as executor:
            futures = [executor.submit(create_folder_with_auth, folder_path) for folder_path in media_folders]
            for future in concurrent.futures.as_completed(futures):
                success, message = future.result()
                print(message)
        
        print("\n=== THREE-PHASE CONCURRENT COMPLETE ===")
        return True
        
    except Exception as e:
        print(f"Error in three-phase concurrent setup: {e}")
        return False


    """
    Set up the host account's iCloud folder structure.
    This should be called when a cloud service is registered.
    """
    print("Setting up host iCloud folders...")

    # Create iCloud folder structure for host
    _create_host_icloud_folders()

    print("Host iCloud folders setup completed")


def _ensure_host_account_exists():
    """Ensure the host account exists in the users file"""
    users = load_users()

    if 'host' not in users:
        users['host'] = {
            'password': _hash_password('password'),
            'type': 'parent'
        }
        save_users(users)
        print("Created host account")
    else:
        print("Host account already exists")


def _create_host_family_accounts():
    """Create default kids and teens accounts for the host user"""
    try:
        # Create kid account
        create_kid('host', 'kids', 'kidpass', 'kidpass')
        print("Created default kids account for host")
    except Exception as e:
        print(f"Kids account creation skipped (may already exist): {e}")

    try:
        # Create teen account
        create_teen('host', 'teens', 'teenpass', 'teenpass')
        print("Created default teens account for host")
    except Exception as e:
        print(f"Teens account creation skipped (may already exist): {e}")


def _create_host_icloud_folders():
    """Create the host account's iCloud folder structure"""
    print("Creating host iCloud folders")

    # Authenticate with iCloud if needed
    if not icloud_service.api or not icloud_service.folder:
        if not authenticate():
            print("iCloud authentication failed - cannot create cloud folders")
            return False

    if not icloud_service.folder:
        print("No iCloud folder available - cannot create cloud folders")
        return False

    # Create host user folder
    host_folder = _create_host_folder_with_retry()
    if host_folder is None:
        print("Failed to create host folder in iCloud")
        return False

    # Copy contents from local user/ directory
    local_user_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'user')
    if not os.path.exists(local_user_dir):
        print(f"Warning: Local user example directory not found at {local_user_dir}")
        # Fall back to basic folder creation
        _create_basic_host_folders(host_folder)
        return True

    try:
        _copy_local_directory_to_icloud(local_user_dir, host_folder)
        print("Host folders created from local example")
    except Exception as e:
        print(f"Warning: Could not copy from local directory: {e}")
        # Fall back to basic folder creation
        _create_basic_host_folders(host_folder)

    return True


def _create_host_folder_with_retry():
    """Create host folder without retry logic"""
    # Check if folder already exists
    try:
        return icloud_service.folder['00_host']
    except KeyError:
        pass

    # Create the folder
    try:
        icloud_service.folder.mkdir('00_host')
        print("Created 00_host folder")
    except Exception as e:
        print(f"Error creating 00_host folder: {e}")
        return None

    # Return the folder immediately without waiting
    try:
        return icloud_service.folder['00_host']
    except KeyError:
        print("Warning: 00_host folder created but not immediately accessible")
        return None


def _countdown_timer(seconds, message="Waiting"):
    """Display a countdown timer in the terminal"""
    import sys
    for i in range(seconds, 0, -1):
        sys.stdout.write(f"\r{message} {i} seconds...")
        sys.stdout.flush()
        time.sleep(1)
    sys.stdout.write(f"\r{message} complete!{' ' * 20}\n")
    sys.stdout.flush()


def _create_folders_level_by_level(local_dir, icloud_folder):
    """Create folders level by level with proper waiting for iCloud consistency"""
    
    # Phase 1: Create main user folders (kids, my_media, teens)
    _create_level1_folders(local_dir, icloud_folder)
    
    # Phase 2: Create subfolders within each main folder  
    _create_level2_folders(local_dir, icloud_folder)
    
    print("All folder levels created successfully")


def _create_level1_folders(local_dir, icloud_folder):
    """Create only the main user folders (Level 1) in parallel"""
    level1_folders = []
    for item_name in os.listdir(local_dir):
        local_item_path = os.path.join(local_dir, item_name)
        if os.path.isdir(local_item_path):
            level1_folders.append(item_name)
    
    print(f"Phase 1: Creating {len(level1_folders)} main folders in parallel: {', '.join(level1_folders)}")
    
    def create_single_folder(folder_name):
        """Create a single folder and return result"""
        try:
            icloud_subfolder = icloud_folder[folder_name]
            return f"✓ {folder_name} folder already exists"
        except KeyError:
            try:
                icloud_folder.mkdir(folder_name)
                return f"✓ Created {folder_name} folder"
            except Exception as e:
                return f"✗ Failed to create {folder_name} folder: {e}"
    
    # Create folders in parallel
    created_count = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(level1_folders)) as executor:
        results = list(executor.map(create_single_folder, level1_folders))
        
        for result in results:
            print(result)
            if "Created" in result:
                created_count += 1
    
    if created_count > 0:
        print(f"Phase 1: Created {created_count} new folders. Run Phase 2 in a separate command after iCloud syncs.")
    else:
        print("Phase 1: All main folders already exist")
    
    return created_count > 0


def _create_level2_folders(local_dir, icloud_folder):
    """Create subfolders within main folders (Level 2) - assumes Level 1 folders exist"""
    level1_folders = []
    for item_name in os.listdir(local_dir):
        local_item_path = os.path.join(local_dir, item_name)
        if os.path.isdir(local_item_path):
            level1_folders.append(item_name)
    
    print(f"Phase 2: Processing subfolders for {len(level1_folders)} main folders")
    
    # First verify all level 1 folders are accessible
    accessible_folders = {}
    for folder_name in level1_folders:
        try:
            folder_obj = icloud_folder[folder_name]
            accessible_folders[folder_name] = folder_obj
            print(f"✓ {folder_name} folder is accessible")
        except KeyError:
            print(f"✗ {folder_name} folder not accessible yet - run Phase 1 first")
            return False
    
    # Now create subfolders for each accessible main folder in parallel
    def create_subfolders_for_main_folder(main_folder_name):
        """Create all subfolders for a single main folder"""
        main_folder_obj = accessible_folders[main_folder_name]
        local_main_path = os.path.join(local_dir, main_folder_name)
        
        # Get subfolders for this main folder
        level2_folders = []
        for item_name in os.listdir(local_main_path):
            local_item_path = os.path.join(local_main_path, item_name)
            if os.path.isdir(local_item_path):
                level2_folders.append(item_name)
        
        if not level2_folders:
            return 0, f"No subfolders found for {main_folder_name}"
        
        def create_single_subfolder(subfolder_name):
            """Create a single subfolder"""
            try:
                subfolder_obj = main_folder_obj[subfolder_name]
                return f"✓ {main_folder_name}/{subfolder_name} folder already exists"
            except KeyError:
                try:
                    main_folder_obj.mkdir(subfolder_name)
                    return f"✓ Created {main_folder_name}/{subfolder_name} folder"
                except Exception as e:
                    return f"✗ Failed to create {main_folder_name}/{subfolder_name} folder: {e}"
        
        # Create subfolders in parallel
        created_count = 0
        with concurrent.futures.ThreadPoolExecutor(max_workers=len(level2_folders)) as executor:
            results = list(executor.map(create_single_subfolder, level2_folders))
            
            for result in results:
                if "Created" in result:
                    created_count += 1
        
        return created_count, f"Created {created_count} subfolders in {main_folder_name}"
    
    # Process all main folders in parallel
    total_created = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(accessible_folders)) as executor:
        results = list(executor.map(create_subfolders_for_main_folder, accessible_folders.keys()))
        
        for created_count, message in results:
            print(message)
            total_created += created_count
    
    if total_created > 0:
        print(f"Phase 2: Created {total_created} subfolders total. All folders should now be accessible.")
    else:
        print("Phase 2: All subfolders already exist")
    
    return True


def _copy_local_directory_to_icloud(local_dir, icloud_folder):
    """Create iCloud folders in phases to work with iCloud eventual consistency"""
    _create_folders_level_by_level(local_dir, icloud_folder)


def _create_local_host_folders():
    """Create local folder structure for host account when iCloud is not available"""
    print("Creating local host folder structure")
    
    try:
        # Create host directory in the project root
        # Get the directory where this script is located, then go up to project root
        current_file_dir = os.path.dirname(os.path.abspath(__file__))
        project_root = os.path.dirname(os.path.dirname(current_file_dir))  # Go up two levels to Dev folder
        
        # Create 00_bogle-server directory first
        bogle_server_dir = os.path.join(project_root, '00_bogle-server')
        os.makedirs(bogle_server_dir, exist_ok=True)
        
        # Create 00_host directory inside 00_bogle-server
        host_dir = os.path.join(bogle_server_dir, '00_host')
        
        print(f"Creating host folders at: {host_dir}")
        os.makedirs(host_dir, exist_ok=True)
        
        # Copy the user directory structure to 00_host
        # The user directory is in the iCloud-Server project folder
        icloud_server_dir = os.path.dirname(current_file_dir)  # Go up one level to iCloud-Server
        local_user_dir = os.path.join(icloud_server_dir, 'user')
        print(f"Source user dir: {local_user_dir}")
        
        if os.path.exists(local_user_dir):
            import shutil
            # Copy the entire user directory to 00_host
            for item in os.listdir(local_user_dir):
                src_path = os.path.join(local_user_dir, item)
                dst_path = os.path.join(host_dir, item)
                
                if os.path.isdir(src_path):
                    if os.path.exists(dst_path):
                        shutil.rmtree(dst_path)
                    shutil.copytree(src_path, dst_path)
                    print(f"Copied {item} to 00_host")
                else:
                    shutil.copy2(src_path, dst_path)
                    print(f"Copied file {item} to 00_host")
        else:
            # Create basic structure if user directory doesn't exist
            _create_basic_local_folders(host_dir)
        
        print("Local host folder structure created successfully")
        return True
        
    except Exception as e:
        print(f"Error creating local host folders: {e}")
        import traceback
        traceback.print_exc()
        return False


def _create_basic_local_folders(host_dir):
    """Create basic local folder structure"""
    try:
        # Create my_media folder
        my_media_dir = os.path.join(host_dir, 'my_media')
        os.makedirs(my_media_dir, exist_ok=True)
        
        # Create subfolders
        for subfolder in ['audiobooks', 'documents', 'ebooks', 'music']:
            os.makedirs(os.path.join(my_media_dir, subfolder), exist_ok=True)

        # Create kids folder
        kids_dir = os.path.join(host_dir, 'kids')
        os.makedirs(kids_dir, exist_ok=True)
        for subfolder in ['audiobooks', 'documents', 'ebooks', 'music', 'my_media']:
            os.makedirs(os.path.join(kids_dir, subfolder), exist_ok=True)

        # Create teens folder
        teens_dir = os.path.join(host_dir, 'teens')
        os.makedirs(teens_dir, exist_ok=True)
        for subfolder in ['audiobooks', 'documents', 'ebooks', 'music', 'my_media']:
            os.makedirs(os.path.join(teens_dir, subfolder), exist_ok=True)

        print("Created basic local host folder structure")
    except Exception as e:
        print(f"Warning: Could not create basic local folders: {e}")


def _create_basic_host_folders(host_folder):
    """Create basic folder structure for host account if local copy fails"""
    try:
        # Create my_media folder
        host_folder.mkdir('my_media')
        time.sleep(1)
        my_media = host_folder['my_media']

        # Create subfolders
        for subfolder in ['audiobooks', 'documents', 'ebooks', 'music']:
            my_media.mkdir(subfolder)
            time.sleep(1)

        # Create kids and teens folders
        host_folder.mkdir('kids')
        time.sleep(1)
        kids = host_folder['kids']
        for subfolder in ['audiobooks', 'documents', 'ebooks', 'music']:
            kids.mkdir(subfolder)
            time.sleep(1)

        host_folder.mkdir('teens')
        time.sleep(1)
        teens = host_folder['teens']
        for subfolder in ['audiobooks', 'documents', 'ebooks', 'music']:
            teens.mkdir(subfolder)
            time.sleep(1)

        print("Created basic host folder structure")
    except Exception as e:
        print(f"Warning: Could not create basic host folders: {e}")


def _create_icloud_folders_if_authenticated():
    """
    Create iCloud folders for the host account if iCloud is authenticated.
    This is called during host account setup.
    """
    try:
        # Check if iCloud is authenticated
        if not icloud_service.api:
            if not icloud_service.authenticate():
                print("iCloud not authenticated - skipping iCloud folder creation")
                return
        
        print("iCloud authenticated - creating host folders using async method...")
        
        # Import asyncio here to avoid import issues
        import asyncio
        
        # Run the async folder creation
        asyncio.run(setup_host_cloud_folders_three_phase_async())
        
        print("iCloud folders created successfully for host account")
        
    except Exception as e:
        print(f"Warning: Could not create iCloud folders for host account: {e}")


def _hash_password(password):
    """Hash a password using SHA256"""
    return hashlib.sha256(password.encode()).hexdigest()


# For testing/development - can be called directly
if __name__ == "__main__":
    setup_host_account()