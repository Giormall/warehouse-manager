"""
WAREHOUSE MANAGER - SMART LAUNCHER
========================

Run this to start the application:
    python run.py

What it does:
1. Checks if setup has been run
2. Validates dependencies
3. Checks database exists
4. Starts API server (if not running)
5. Launches desktop application

This is the ONLY file you need to run after setup!
"""

import sys
import os
from pathlib import Path
import subprocess
import time

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent))

def print_header(text):
    """Print formatted header"""
    print("\n" + "=" * 70)
    print(f"  {text}")
    print("=" * 70)

def check_setup():
    """Check if initial setup has been completed"""
    print("\n[1/5] Checking initial setup...")
    
    base_dir = Path(__file__).parent
    db_path = base_dir / "warehouse.db"
    
    if not db_path.exists():
        print("   Database not found!")
        print("\n  [!] Please run setup first:")
        print("     python setup.py")
        return False
    
    print("   Database found")
    
    # Check directories
    required_dirs = [
        base_dir / "assets",
        base_dir / "exports",
        base_dir / "logs"
    ]
    
    missing_dirs = [d for d in required_dirs if not d.exists()]
    
    if missing_dirs:
        print(f"   Missing directories: {len(missing_dirs)}")
        print("\n  [!] Please run setup first:")
        print("     python setup.py")
        return False
    
    print("   Directory structure OK")
    print("   Setup complete")
    return True

def check_dependencies():
    """Quick check of critical dependencies"""
    print("\n[2/5] Checking dependencies...")
    
    critical_modules = ['customtkinter', 'fastapi', 'PIL']
    
    for module in critical_modules:
        try:
            __import__(module)
        except ImportError:
            print(f"   Missing: {module}")
            print("\n  [!] Please install dependencies:")
            print("     pip install -r requirements.txt")
            return False
    
    print("   All critical dependencies installed")
    return True

def check_database():
    """Validate database integrity"""
    print("\n[3/5] Validating database...")
    
    try:
        import sqlite3
        db_path = Path(__file__).parent / "warehouse.db"
        
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Check if tables exist
        cursor.execute("""
            SELECT name FROM sqlite_master 
            WHERE type='table' AND name IN (
                'products', 'customers', 'suppliers', 'serials', 'users'
            )
        """)
        
        tables = [row[0] for row in cursor.fetchall()]
        required_tables = ['products', 'customers', 'suppliers', 'serials', 'users']
        
        missing_tables = [t for t in required_tables if t not in tables]
        
        if missing_tables:
            print(f"   Missing tables: {missing_tables}")
            print("\n  [!] Please run setup to recreate database:")
            print("     python setup.py")
            conn.close()
            return False
        
        conn.close()
        print("   Database structure OK")
        return True
        
    except Exception as e:
        print(f"   Database error: {e}")
        return False

def start_server():
    """Check if server is running, start if needed"""
    print("\n[4/5] Checking API server...")
    
    try:
        import requests
        response = requests.get("http://localhost:8000/api/health", timeout=2)
        if response.status_code == 200:
            print("   API server is already running")
            return True
    except:
        pass
    
    print("  [i] Starting API server...")
    
    # Start server in background
    try:
        # Import here to avoid circular imports
        import config
        
        # Check if we should auto-start server
        print("  [i] Server will be started by main.py")
        return True
        
    except Exception as e:
        print(f"  [!] Could not verify server config: {e}")
        print("  [i] Server will be started by main.py")
        return True

def start_application():
    """Launch the main application"""
    print("\n[5/5] Starting application...")
    
    try:
        # Import main application
        print("   Loading application...")
        
        # Check if main.py exists
        main_path = Path(__file__).parent / "main.py"
        if not main_path.exists():
            print("   main.py not found!")
            return False
        
        # Import and run
        import main
        
        print("   Application started!")
        return True
        
    except Exception as e:
        print(f"   Failed to start application: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Main launcher routine"""
    print_header("WAREHOUSE MANAGER - LAUNCHER")
    print("  Warehouse Management System")
    print("=" * 70)
    
    # Pre-flight checks
    if not check_setup():
        input("\nPress Enter to exit...")
        return 1
    
    if not check_dependencies():
        input("\nPress Enter to exit...")
        return 1
    
    if not check_database():
        input("\nPress Enter to exit...")
        return 1
    
    if not start_server():
        print("\n  [!] Server check failed, but continuing...")
    
    print_header("[OK] ALL CHECKS PASSED")
    print("  Starting application now...")
    print("=" * 70)
    
    # Small delay for readability
    time.sleep(1)
    
    # Start application
    if start_application():
        return 0
    else:
        print("\n Application failed to start")
        input("\nPress Enter to exit...")
        return 1

if __name__ == "__main__":
    try:
        exit_code = main()
        sys.exit(exit_code)
    except KeyboardInterrupt:
        print("\n\nApplication cancelled by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        input("\nPress Enter to exit...")
        sys.exit(1)
