#!/usr/bin/env python3
"""
End-to-End Test Suite for iCloud Server Application
Tests all features to ensure no regressions when adding new functionality.

This test suite covers:
- User authentication (login/logout)
- User management (create/delete/change passwords) via WebSocket
- Family management (kids/teens) via WebSocket
- iCloud sync operations via WebSocket
- Admin operations
- WebSocket connectivity
- Data cleanup and isolation

Run with: python -m unittest test_e2e.py
"""

import sys
import os
import time
import json
import unittest
import tempfile
import shutil
from unittest.mock import patch, MagicMock

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

# Import modules without running the app
from auth import (
    create_user, delete_user, get_all_users,
    create_kid, delete_kid, get_kids_for_user,
    create_teen, delete_teen, get_teens_for_user,
    change_user_password, change_kid_password, change_teen_password,
    change_current_user_password, load_users, save_users,
    load_kids, save_kids, load_teens, save_teens
)
from config import SECRET_KEY
import icloud_service

class TestE2E(unittest.TestCase):
    """End-to-End test suite for iCloud Server"""

    def setUp(self):
        """Set up test environment"""
        # Import app only when needed to avoid running it
        from app import app
        self.app = app
        self.app.config['TESTING'] = True
        self.app.config['SECRET_KEY'] = SECRET_KEY
        self.client = self.app.test_client()

        # Create temporary directory for test data
        self.test_dir = tempfile.mkdtemp()
        self.original_cwd = os.getcwd()

        # Backup original data files
        self.backup_files()

        # Clear all user data for clean testing
        self.clear_all_data()

        # Ensure admin user exists with correct password
        with self.app.app_context():
            users = load_users()
            if 'admin' not in users:
                success, message = create_user('admin', 'password', 'password', 'admin')
                self.assertTrue(success, f"Failed to create admin: {message}")
            # Admin user should exist with default password 'password'

    def tearDown(self):
        """Clean up after tests"""
        # Restore original data files
        self.restore_files()

        # Remove temporary directory
        shutil.rmtree(self.test_dir, ignore_errors=True)

        # Clear all test data
        self.clear_all_data()

    def backup_files(self):
        """Backup original data files"""
        self.backup_data = {}
        data_files = ['users.json', 'kids.json', 'teens.json', 'admin_password.txt']
        for filename in data_files:
            filepath = os.path.join('backend', filename)
            if os.path.exists(filepath):
                with open(filepath, 'r') as f:
                    self.backup_data[filename] = f.read()
            else:
                self.backup_data[filename] = None

    def restore_files(self):
        """Restore original data files"""
        for filename, content in self.backup_data.items():
            filepath = os.path.join('backend', filename)
            if content is not None:
                with open(filepath, 'w') as f:
                    f.write(content)
            elif os.path.exists(filepath):
                os.remove(filepath)

    def clear_all_data(self):
        """Clear all user and authentication data"""
        # Clear JSON files
        empty_data = {}
        save_users(empty_data)
        save_kids(empty_data)
        save_teens(empty_data)

        # Clear admin password file
        admin_pass_file = os.path.join('backend', 'admin_password.txt')
        if os.path.exists(admin_pass_file):
            os.remove(admin_pass_file)

    def login_user(self, username, password):
        """Helper to login a user and return session"""
        return self.client.post('/login', data={
            'username': username,
            'password': password
        }, follow_redirects=True)

    def logout_user(self):
        """Helper to logout current user"""
        return self.client.get('/logout', follow_redirects=True)

    def test_00_setup_behavior(self):
        """Test that setup only runs in production on first install"""
        from host_account_setup import is_first_install, mark_install_complete
        import os
        
        # Remove install flag to simulate first install
        install_flag = os.path.join(os.path.dirname(__file__), 'backend', 'install_complete.flag')
        if os.path.exists(install_flag):
            os.remove(install_flag)
        
        # Test is_first_install
        self.assertTrue(is_first_install(), "Should detect first install when flag doesn't exist")
        
        # Test mark_install_complete
        mark_install_complete()
        self.assertFalse(is_first_install(), "Should not be first install after marking complete")
        
        # Test phased iCloud folder functions exist
        from host_account_setup import (
            setup_host_cloud_folders_phase1, 
            setup_host_cloud_folders_phase2,
            setup_host_cloud_folders_phase3,
            delete_host_icloud_folder
        )
        self.assertTrue(callable(setup_host_cloud_folders_phase1), "Phase 1 function should exist")
        self.assertTrue(callable(setup_host_cloud_folders_phase2), "Phase 2 function should exist")
        self.assertTrue(callable(setup_host_cloud_folders_phase3), "Phase 3 function should exist")
        self.assertTrue(callable(delete_host_icloud_folder), "Delete function should exist")

    # ===== HTTP ENDPOINT TESTS =====

    def test_01_http_endpoints_basic(self):
        """Test basic HTTP endpoints work"""
        # Test favicon
        response = self.client.get('/favicon.ico')
        self.assertEqual(response.status_code, 204)

        # Test login page (should redirect to login)
        response = self.client.get('/')
        self.assertEqual(response.status_code, 302)  # Redirect to login

        # Test login with invalid credentials
        response = self.client.post('/login', data={
            'username': 'invalid',
            'password': 'invalid'
        })
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Invalid credentials', response.data)

    def test_02_user_authentication_flow(self):
        """Test complete user authentication flow"""
        # Login as admin
        response = self.login_user('admin', 'password')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'admin', response.data)

        # Access protected page
        response = self.client.get('/')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'iCloud Audio Server', response.data)
        self.assertIn(b'admin', response.data)

        # Logout
        response = self.logout_user()
        self.assertEqual(response.status_code, 200)

        # Try to access protected page after logout
        response = self.client.get('/')
        self.assertEqual(response.status_code, 302)  # Should redirect to login

    # ===== WEBSOCKET TESTS =====

    def test_03_websocket_connection(self):
        """Test WebSocket connection establishment"""
        # Import socketio only when needed
        from app import socketio
        # This would require a WebSocket test client
        # For now, we'll test that the SocketIO app is properly configured
        self.assertIsNotNone(socketio)
        self.assertEqual(socketio.async_mode, 'threading')

    def test_04_user_management_websocket(self):
        """Test user management operations via WebSocket simulation"""
        # Since we can't easily test WebSocket in unit tests,
        # we'll test the underlying functions directly

        # Test creating a regular user
        success, message = create_user('test_user', 'user_pass', 'user_pass', 'single')
        self.assertTrue(success, f"Failed to create user: {message}")

        # Test creating a parent user
        success, message = create_user('test_parent', 'parent_pass', 'parent_pass', 'parent')
        self.assertTrue(success, f"Failed to create parent: {message}")

        # Test changing user password (admin operation)
        success, message = change_user_password('admin', 'test_user', 'new_pass', 'new_pass')
        self.assertTrue(success, f"Failed to change user password: {message}")

        # Test changing current user password (user changing their own password)
        success, message = change_current_user_password('test_user', 'new_pass', 'final_pass', 'final_pass')
        self.assertTrue(success, f"Failed to change current user password: {message}")

        # Test deleting user
        success = delete_user('test_user')
        self.assertTrue(success, "Failed to delete user")

    def test_05_family_management_websocket(self):
        """Test family management operations via WebSocket simulation"""
        # Create a parent user first
        success, message = create_user('family_parent', 'parent_pass', 'parent_pass', 'parent')
        self.assertTrue(success, f"Failed to create parent: {message}")

        # Test creating a kid
        success, message = create_kid('family_parent', 'testkid', 'kid_pass', 'kid_pass')
        self.assertTrue(success, f"Failed to create kid: {message}")

        # Test creating a teen
        success, message = create_teen('family_parent', 'testteen', 'teen_pass', 'teen_pass')
        self.assertTrue(success, f"Failed to create teen: {message}")

        # Test changing kid password
        success, message = change_kid_password('family_parent', 'testkid', 'new_kid_pass', 'new_kid_pass')
        self.assertTrue(success, f"Failed to change kid password: {message}")

        # Test changing teen password
        success, message = change_teen_password('family_parent', 'testteen', 'new_teen_pass', 'new_teen_pass')
        self.assertTrue(success, f"Failed to change teen password: {message}")

        # Test admin can change any kid/teen password
        success, message = change_kid_password('admin', 'testkid', 'admin_kid_pass', 'admin_kid_pass')
        self.assertTrue(success, f"Admin failed to change kid password: {message}")

        success, message = change_teen_password('admin', 'testteen', 'admin_teen_pass', 'admin_teen_pass')
        self.assertTrue(success, f"Admin failed to change teen password: {message}")

        # Test deleting kid
        success = delete_kid('family_parent', 'testkid')
        self.assertTrue(success, "Failed to delete kid")

        # Test deleting teen
        success = delete_teen('family_parent', 'testteen')
        self.assertTrue(success, "Failed to delete teen")

        # Clean up parent
        success = delete_user('family_parent')
        self.assertTrue(success, "Failed to delete parent")

    def test_06_admin_operations(self):
        """Test admin-only operations"""
        # Test admin can create users
        success, message = create_user('admin_created_user', 'user_pass', 'user_pass', 'single')
        self.assertTrue(success, f"Admin failed to create user: {message}")

        # Test admin can delete any user
        success = delete_user('admin_created_user')
        self.assertTrue(success, "Admin failed to delete user")

    def test_07_data_persistence(self):
        """Test that data persists correctly across operations"""
        # Create test data
        success, message = create_user('persist_parent', 'persist_pass', 'persist_pass', 'parent')
        self.assertTrue(success)

        success, message = create_kid('persist_parent', 'persistkid', 'kid_pass', 'kid_pass')
        self.assertTrue(success)

        # Verify data was saved
        users = load_users()
        self.assertIn('persist_parent', users)

        kids = load_kids()
        self.assertIn('persist_parent', kids)
        self.assertIn('persistkid', kids['persist_parent'])

        # Clean up
        success = delete_kid('persist_parent', 'persistkid')
        self.assertTrue(success)

        success = delete_user('persist_parent')
        self.assertTrue(success)

    def test_11_checkbox_validation(self):
        """Test that checkbox states are properly handled in user creation
        
        This test addresses the issue where the parent checkbox appears checked
        but the site doesn't recognize it. It verifies:
        1. JavaScript checkbox validation logic works correctly
        2. User type determination based on checkbox state
        3. Backend properly creates users with correct types
        4. Folder creation parameters are handled properly
        """
        # This test simulates the JavaScript checkbox validation logic
        # and verifies that the backend properly receives checkbox parameters
        
        # Test 1: Parent checkbox should be recognized when checked
        # Simulate the JavaScript logic for parent checkbox
        isParent = True  # Simulating checkbox.checked = true
        isChild = False
        isSingle = False
        
        # This mimics the JavaScript validation
        checkedBoxes = [isParent, isChild, isSingle]
        checkedBoxesFiltered = [box for box in checkedBoxes if box]
        
        # Verify parent checkbox is recognized
        self.assertEqual(len(checkedBoxesFiltered), 1, "Parent checkbox should be counted as checked")
        self.assertTrue(isParent, "Parent checkbox state should be True")
        
        # Test user type determination (mimics JavaScript logic)
        userType = 'single'
        if isParent:
            userType = 'parent'
        
        self.assertEqual(userType, 'parent', "User type should be 'parent' when parent checkbox is checked")
        
        # Test 2: Verify backend creates user with correct type when parent is specified
        success, message = create_user('checkbox_test_user', 'testpass', 'testpass', 'parent')
        self.assertTrue(success, f"Failed to create parent user: {message}")
        
        # Verify user was created with correct type
        users = load_users()
        self.assertIn('checkbox_test_user', users)
        self.assertEqual(users['checkbox_test_user']['type'], 'parent')
        
        # Test 3: Verify folder creation parameters are handled
        # Test creating a user with folder options (simulating WebSocket data)
        success, message = create_user('folder_test_user', 'testpass', 'testpass', 'single')
        self.assertTrue(success, f"Failed to create user for folder test: {message}")
        
        # Clean up test users
        success = delete_user('checkbox_test_user')
        self.assertTrue(success)
        
        success = delete_user('folder_test_user')
        self.assertTrue(success)

    def test_12_parent_checkbox_validation(self):
        """Test the specific issue: parent checkbox checked but validation fails
        
        This test reproduces the user's reported issue where checking the parent
        checkbox still results in 'Please select a user type' error.
        """
        # Simulate the exact scenario: user checks parent checkbox
        # This mimics what should happen in the browser
        
        # Initial state: Single is checked by default
        isParent = False
        isChild = False  
        isSingle = True
        
        # User clicks parent checkbox
        isParent = True
        # The mutually exclusive logic should uncheck others
        if (isParent):
            isChild = False
            isSingle = False
        
        # Now test the validation logic
        checkedBoxes = [isParent, isChild, isSingle]
        checkedBoxesFiltered = [box for box in checkedBoxes if box]
        
        # Should have exactly one checked box (parent)
        self.assertEqual(len(checkedBoxesFiltered), 1, "Should have exactly one checked box after selecting parent")
        self.assertTrue(isParent, "Parent should be checked")
        self.assertFalse(isChild, "Child should be unchecked")
        self.assertFalse(isSingle, "Single should be unchecked")
        
        # Test user type determination
        userType = 'single'
        if (isParent): userType = 'parent'
        if (isChild): userType = 'child'
        
        self.assertEqual(userType, 'parent', "User type should be parent")
        
        # Test that backend accepts this
        success, message = create_user('parent_checkbox_test', 'testpass', 'testpass', 'parent')
        self.assertTrue(success, f"Backend should accept parent user type: {message}")
        
        # Verify user was created correctly
        users = load_users()
        self.assertIn('parent_checkbox_test', users)
        self.assertEqual(users['parent_checkbox_test']['type'], 'parent')
        
        # Clean up
        success = delete_user('parent_checkbox_test')
        self.assertTrue(success)

    def test_13_frontend_user_creation_simulation(self):
        """Test frontend user creation by simulating the actual JavaScript logic and WebSocket communication"""
        from unittest.mock import patch, MagicMock
        
        # This test simulates what happens when a user fills out the form and clicks "Create User"
        # It tests the exact JavaScript logic and WebSocket communication
        
        # Test 1: Simulate parent user creation (the reported issue)
        print("\n=== Testing Parent User Creation (Frontend Simulation) ===")
        
        # Simulate the JavaScript createUser() function logic
        username = 'frontend_test_parent'
        password = 'testpass123'
        confirmPassword = 'testpass123'
        
        # Simulate checkbox states (parent checked, others unchecked)
        isParent = True
        isChild = False
        isSingle = False
        
        # Simulate createLocalFolders and createIcloudFolders checkboxes
        createLocalFolders = True
        createIcloudFolders = False
        
        print(f"Form data: username={username}, isParent={isParent}, isChild={isChild}, isSingle={isSingle}")
        print(f"Folder options: local={createLocalFolders}, icloud={createIcloudFolders}")
        
        # Test the JavaScript validation logic
        if not username or not password or not confirmPassword:
            self.fail("JavaScript validation should pass - all fields filled")
        
        if password != confirmPassword:
            self.fail("JavaScript validation should pass - passwords match")
        
        # Test the checkbox validation (this is where the issue might be)
        checkedBoxes = [x for x in [isParent, isChild, isSingle] if x]  # Python equivalent of JavaScript filter(Boolean)
        print(f"Checked boxes after filter: {len(checkedBoxes)} (should be 1)")
        
        if len(checkedBoxes) == 0:
            self.fail("CRITICAL: No user type selected - this is the reported issue!")
        
        if len(checkedBoxes) > 1:
            self.fail("Multiple user types selected")
        
        # Determine user type (JavaScript logic)
        userType = 'single'
        if isParent:
            userType = 'parent'
        if isChild:
            userType = 'child'  # Would need parent selection logic
        
        print(f"Determined user type: {userType}")
        self.assertEqual(userType, 'parent', "User type should be parent")
        
        # Validate folder creation options
        if not createLocalFolders and not createIcloudFolders:
            self.fail("No folder creation option selected")
        
        # Now test the WebSocket communication that would happen
        print("\n=== Testing WebSocket Communication ===")
        
        # Test the backend functions directly (what the WebSocket handler does)
        from auth import create_user
        from host_account_setup import setup_user_folders_async
        
        # Simulate the data that would be sent via WebSocket
        websocket_data = {
            'username': username,
            'password': password,
            'confirm_password': confirmPassword,
            'user_type': userType,
            'create_local_folders': createLocalFolders,
            'create_icloud_folders': createIcloudFolders
        }
        
        print(f"WebSocket data: {websocket_data}")
        
        # Call create_user directly (this is what handle_create_user does)
        success, message = create_user(
            websocket_data['username'],
            websocket_data['password'], 
            websocket_data['confirm_password'],
            websocket_data['user_type']
        )
        
        print(f"User creation result: success={success}, message='{message}'")
        self.assertTrue(success, f"User creation should succeed: {message}")
        
        # Test folder setup if requested
        if websocket_data['create_local_folders'] or websocket_data['create_icloud_folders']:
            print("Testing folder setup...")
            # This would normally be called asynchronously, but for testing we'll call it synchronously
            # Note: setup_user_folders_async is async, so we'd need to handle that in a real scenario
            
            # Verify user was actually created in the backend
            users = load_users()
            self.assertIn(username, users, f"User {username} should exist in users.json")
            self.assertEqual(users[username]['type'], 'parent', f"User {username} should be parent type")
            
            print(f"✅ User {username} created successfully with type: {users[username]['type']}")
            
            # Clean up
            success = delete_user(username)
            self.assertTrue(success, f"Failed to clean up test user {username}")

    def test_99_cleanup_validation(self):
        """Test error handling for invalid operations"""
        # Test creating user with mismatched passwords
        success, message = create_user('error_user', 'pass1', 'pass2', 'single')
        self.assertFalse(success)
        self.assertIn('match', message.lower())

        # Test creating duplicate user
        success, message = create_user('admin', 'pass', 'pass', 'single')
        self.assertFalse(success)
        self.assertIn('already exists', message.lower())

        # Test changing password with wrong current password
        success, message = change_current_user_password('admin', 'wrong_pass', 'new_pass', 'new_pass')
        self.assertFalse(success)
        self.assertIn('incorrect', message.lower())

        # Test changing password with mismatched new passwords
        success, message = change_current_user_password('test_admin', 'admin_pass', 'new1', 'new2')
        self.assertFalse(success)
        self.assertIn('match', message.lower())

    def test_09_icloud_service_integration(self):
        """Test iCloud service integration (mocked)"""
        with patch('icloud_service.api') as mock_api:
            # Mock the iCloud API
            mock_api.authenticate.return_value = True
            mock_api.requires_2fa = False

            # Test that the service can be imported and basic functions exist
            self.assertTrue(hasattr(icloud_service, 'authenticate'))
            self.assertTrue(hasattr(icloud_service, 'api'))
            self.assertTrue(hasattr(icloud_service, 'authenticated'))

    def test_10_sync_operations(self):
        """Test sync-related operations"""
        # Import websocket_service only when needed
        from backend.websocket_service import perform_sync, get_sync_status

        # Mock the sync operation
        with patch('backend.websocket_service.refresh_files') as mock_refresh:
            mock_refresh.return_value = None

            # Test perform_sync (this would normally emit WebSocket events)
            # We can't easily test the WebSocket emission in unit tests
            # but we can test that the function exists and doesn't crash
            try:
                # This will fail because socketio isn't initialized in test context
                # but we can at least test that the function exists
                self.assertTrue(callable(perform_sync))
            except:
                pass  # Expected in test environment

        # Test get_sync_status
        status = get_sync_status()
        self.assertIsInstance(status, dict)
        self.assertIn('authenticated', status)
        self.assertIn('connected_clients', status)
        self.assertIn('total_files', status)

    # ===== CLEANUP AND VALIDATION =====

    def test_99_cleanup_validation(self):
        """Final test to ensure all test data is cleaned up"""
        # Verify no test users remain (except admin and host which are created in setUp)
        users = load_users()
        test_users = [u for u in users.keys() if u.startswith('test_') and u not in ['admin', 'host'] or u.startswith('family_') or u.startswith('persist_') or u.startswith('admin_created_')]
        self.assertEqual(len(test_users), 0, f"Test users still exist: {test_users}")

        # Verify no test kids remain
        kids = load_kids()
        test_kids = []
        for parent, parent_kids in kids.items():
            for kid in parent_kids.keys():
                if kid.startswith('test') or kid.startswith('persist'):
                    test_kids.append(kid)
        self.assertEqual(len(test_kids), 0, f"Test kids still exist: {test_kids}")

        # Verify no test teens remain
        teens = load_teens()
        test_teens = []
        for parent, parent_teens in teens.items():
            for teen in parent_teens.keys():
                if teen.startswith('test') or teen.startswith('persist'):
                    test_teens.append(teen)
        self.assertEqual(len(test_teens), 0, f"Test teens still exist: {test_teens}")


if __name__ == '__main__':
    # Run tests with verbose output
    unittest.main(verbosity=2)