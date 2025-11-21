#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
OIDC Database Migration Script for Calibre-Web

This script creates the necessary database tables and columns for OIDC authentication.
It is safe to run multiple times - existing tables/columns will be skipped.

Usage:
    python migrate_oidc.py [--dry-run] [--force]

Options:
    --dry-run    Show what would be done without making changes
    --force      Drop existing OIDC tables and recreate (CAUTION: data loss!)
    --help       Show this help message

Requirements:
    - Run from the Calibre-Web root directory
    - Database must be accessible
    - Application must be stopped (recommended)

Examples:
    # Normal migration (recommended)
    python migrate_oidc.py

    # Preview changes without applying
    python migrate_oidc.py --dry-run

    # Reset OIDC tables (destroys existing OIDC data)
    python migrate_oidc.py --force
"""

import sys
import os
import argparse
from pathlib import Path

# Add current directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def print_banner():
    """Print script banner"""
    print("=" * 70)
    print("  Calibre-Web OIDC Database Migration")
    print("=" * 70)
    print()


def check_environment():
    """Check if we're in the correct directory and can import required modules"""
    print("🔍 Checking environment...")

    # Check if we're in the Calibre-Web directory
    if not Path("cps").exists() or not Path("cps/__init__.py").exists():
        print("❌ ERROR: Not in Calibre-Web root directory")
        print("   Please run this script from the Calibre-Web installation directory")
        return False

    # Check if OIDC module exists
    if not Path("cps/oidc").exists():
        print("❌ ERROR: OIDC module not found at cps/oidc/")
        print("   Make sure you're on the correct branch with OIDC support")
        return False

    print("✅ Environment check passed")
    return True


def import_modules():
    """Import required Calibre-Web modules"""
    print("\n📦 Importing Calibre-Web modules...")

    try:
        # Import database session
        from cps import ub
        print("   ✓ Database session imported")

        # Import migration functions
        from cps.oidc.migration import upgrade_database, downgrade_database
        print("   ✓ Migration functions imported")

        # Import models to ensure they're registered
        from cps.oidc import models
        print("   ✓ OIDC models imported")

        print("✅ All modules imported successfully")
        return ub, upgrade_database, downgrade_database

    except ImportError as e:
        print(f"❌ ERROR: Failed to import required modules")
        print(f"   {str(e)}")
        print("\n   Possible causes:")
        print("   - Dependencies not installed (run: pip install -r requirements.txt)")
        print("   - Database not configured")
        print("   - Application not properly initialized")
        return None, None, None


def check_database_connection(ub):
    """Test database connection"""
    print("\n🔌 Testing database connection...")

    try:
        # Try a simple query
        ub.session.execute("SELECT 1")
        print("✅ Database connection successful")
        return True
    except Exception as e:
        print(f"❌ ERROR: Cannot connect to database")
        print(f"   {str(e)}")
        print("\n   Possible causes:")
        print("   - Database file not found or inaccessible")
        print("   - Database is locked (stop Calibre-Web first)")
        print("   - Insufficient permissions")
        return False


def show_current_state(ub):
    """Show current database state"""
    print("\n📊 Current database state:")

    try:
        from sqlalchemy import inspect
        inspector = inspect(ub.session.bind)
        existing_tables = inspector.get_table_names()

        oidc_tables = [
            'oidc_config',
            'oidc_user_mapping',
            'oidc_tokens',
            'oidc_sessions',
            'oidc_audit_log'
        ]

        for table in oidc_tables:
            if table in existing_tables:
                # Count rows
                try:
                    count = ub.session.execute(f"SELECT COUNT(*) FROM {table}").scalar()
                    print(f"   ✓ {table:<25} EXISTS ({count} rows)")
                except:
                    print(f"   ✓ {table:<25} EXISTS")
            else:
                print(f"   ✗ {table:<25} NOT FOUND")

        # Check if user table has OIDC columns
        try:
            user_columns = [col['name'] for col in inspector.get_columns('user')]
            oidc_columns = ['oidc_enabled', 'oidc_subject', 'last_oidc_sync', 'account_source']

            print("\n   User table OIDC columns:")
            for col in oidc_columns:
                status = "✓" if col in user_columns else "✗"
                print(f"   {status} {col}")
        except Exception as e:
            print(f"   ⚠ Could not inspect user table: {e}")

    except Exception as e:
        print(f"   ⚠ Could not inspect database: {e}")


def run_migration(ub, upgrade_database, dry_run=False):
    """Run the database migration"""
    print("\n" + "=" * 70)
    if dry_run:
        print("🔍 DRY RUN MODE - No changes will be made")
    else:
        print("🚀 Starting OIDC database migration...")
    print("=" * 70)

    if dry_run:
        print("\nThe following changes would be made:")
        print("  1. Create OIDC tables (if not exists):")
        print("     - oidc_config")
        print("     - oidc_user_mapping")
        print("     - oidc_tokens")
        print("     - oidc_sessions")
        print("     - oidc_audit_log")
        print("\n  2. Add columns to user table (if not exists):")
        print("     - oidc_enabled (BOOLEAN)")
        print("     - oidc_subject (VARCHAR)")
        print("     - last_oidc_sync (DATETIME)")
        print("     - account_source (VARCHAR)")
        print("\n✅ Dry run complete - no changes made")
        return True

    try:
        print("\n⏳ Running migration...")
        success, message = upgrade_database(ub.session)

        if success:
            print(f"✅ Migration completed successfully!")
            print(f"   {message}")
            return True
        else:
            print(f"❌ Migration failed!")
            print(f"   {message}")
            return False

    except Exception as e:
        print(f"❌ ERROR: Migration failed with exception")
        print(f"   {str(e)}")
        import traceback
        print("\nFull traceback:")
        traceback.print_exc()
        return False


def run_downgrade(ub, downgrade_database, force=False):
    """Drop OIDC tables (force mode)"""
    if not force:
        print("❌ Downgrade requires --force flag")
        return False

    print("\n" + "=" * 70)
    print("⚠️  WARNING: FORCE MODE - Dropping OIDC tables")
    print("=" * 70)
    print("\n🗑️  This will DELETE all OIDC data including:")
    print("   - OIDC configuration")
    print("   - User OIDC mappings")
    print("   - Stored tokens")
    print("   - Audit logs")
    print("\n⚠️  This action CANNOT be undone!")

    response = input("\nType 'DELETE' to confirm: ")
    if response != 'DELETE':
        print("❌ Aborted - confirmation not received")
        return False

    try:
        print("\n⏳ Dropping OIDC tables...")
        success, message = downgrade_database(ub.session)

        if success:
            print(f"✅ Downgrade completed")
            print(f"   {message}")
            return True
        else:
            print(f"❌ Downgrade failed")
            print(f"   {message}")
            return False

    except Exception as e:
        print(f"❌ ERROR: Downgrade failed with exception")
        print(f"   {str(e)}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Main migration script"""
    # Parse arguments
    parser = argparse.ArgumentParser(
        description='OIDC Database Migration for Calibre-Web',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )
    parser.add_argument('--dry-run', action='store_true',
                       help='Show what would be done without making changes')
    parser.add_argument('--force', action='store_true',
                       help='Drop existing OIDC tables and recreate (CAUTION: data loss!)')
    args = parser.parse_args()

    # Print banner
    print_banner()

    # Check environment
    if not check_environment():
        return 1

    # Import modules
    ub, upgrade_database, downgrade_database = import_modules()
    if ub is None:
        return 1

    # Check database connection
    if not check_database_connection(ub):
        return 1

    # Show current state
    show_current_state(ub)

    # Run migration or downgrade
    if args.force:
        if not run_downgrade(ub, downgrade_database, force=True):
            return 1
        print("\n⏳ Now running migration to recreate tables...")
        if not run_migration(ub, upgrade_database, dry_run=False):
            return 1
    else:
        if not run_migration(ub, upgrade_database, dry_run=args.dry_run):
            return 1

    # Show final state
    if not args.dry_run:
        print("\n" + "=" * 70)
        print("📊 Final database state:")
        print("=" * 70)
        show_current_state(ub)

    # Success message
    print("\n" + "=" * 70)
    print("✅ Migration script completed successfully!")
    print("=" * 70)

    if not args.dry_run and not args.force:
        print("\n📝 Next steps:")
        print("   1. Start Calibre-Web")
        print("   2. Log in as admin")
        print("   3. Go to Admin Panel → OIDC Configuration")
        print("   4. Configure your WHMCS provider")
        print("   5. Enable OIDC authentication")
        print("\n📚 See cps/oidc/README.md for detailed configuration guide")

    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n\n⚠️  Migration interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n\n❌ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
