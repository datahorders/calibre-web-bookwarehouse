# Database Migration Guide

This document explains how Calibre-Web handles database migrations, particularly for OIDC and product-based access control features.

## Overview

Calibre-Web uses an automatic migration system that runs on every startup. Migrations are:

- **Idempotent**: Safe to run multiple times
- **Non-destructive**: Never deletes existing data
- **Automatic**: No manual intervention required
- **Verified**: Includes post-migration verification

## Migration Process

### Automatic Migration on Startup

When Calibre-Web starts, it automatically:

1. **Creates missing tables** if they don't exist
2. **Adds missing columns** to existing tables
3. **Migrates OIDC features** (user columns, tokens, audit logs)
4. **Migrates product access control** (product mappings, permission columns)
5. **Verifies migrations** completed successfully

### Migration Components

#### 1. Core Tables

Created if missing:
- `archived_book` - Archived book records
- `thumbnail` - Book cover thumbnails
- `api_cached_books` - API response cache
- `book_request` - Book purchase requests

#### 2. OIDC Tables

Created if missing:
- `oidc_config` - OIDC provider configuration
- `oidc_user_mapping` - User identity mapping
- `oidc_tokens` - OAuth2 tokens (encrypted)
- `oidc_sessions` - PKCE session tracking
- `oidc_audit_log` - Authentication event log
- `oidc_product_mapping` - Product → Permission mappings

#### 3. User Table OIDC Columns

Added to `user` table if missing:
- `oidc_enabled` (Boolean) - OIDC authentication enabled flag
- `oidc_subject` (String) - OIDC subject identifier (sub claim)
- `last_oidc_sync` (DateTime) - Last sync timestamp
- `account_source` (String) - Account source ('local' or 'oidc')

#### 4. Product-Based Access Control Columns

Added to `oidc_user_mapping` if missing:
- `active_products` (Text) - JSON array of active WHMCS products
- `product_permissions` (Integer) - Cached product permissions
- `last_product_sync` (DateTime) - Last product sync timestamp

Added to `oidc_config` if missing:
- `products_claim` (String) - Products claim name (default: 'products')
- `enable_product_mapping` (Boolean) - Enable product-based access
- `product_permission_mode` (String) - Permission mode (replace/combine/products_only)
- `fallback_to_role_mapping` (Boolean) - Fallback to roles if no products

## Migration Functions

### `migrate_Database(session)`

Main migration orchestrator. Runs all migrations in order:

```python
def migrate_Database(_session):
    # Step 1: Create missing tables
    add_missing_tables(engine, _session)

    # Step 2: Migrate core tables
    migrate_registration_table(engine, _session)
    migrate_user_session_table(engine, _session)

    # Step 3: Migrate OIDC features
    migrate_oidc_user_columns(engine, _session)
    migrate_oidc_product_columns(engine, _session)

    # Step 4: Verify migrations
    verification = verify_oidc_migration(_session)
```

Location: `cps/ub.py:960`

### `add_missing_tables(engine, session)`

Creates missing database tables.

**Features:**
- Checks each table before creating
- Handles OIDC module import errors gracefully
- Logs success/failure for each table

Location: `cps/ub.py:631`

### `migrate_oidc_user_columns(engine, session)`

Adds OIDC columns to the user table.

**Features:**
- Idempotent: Checks if columns exist first
- Per-column error handling
- Transaction rollback on failure
- Comprehensive logging

**Returns:** `True` if successful, `False` otherwise

Location: `cps/ub.py:688`

### `migrate_oidc_product_columns(engine, session)`

Adds product-based access control columns to OIDC tables.

**Features:**
- Migrates both `oidc_user_mapping` and `oidc_config`
- Individual column error handling
- Transaction rollback per table
- Continues if one migration fails

**Returns:** `True` if all successful, `False` if any failed

Location: `cps/ub.py:751`

### `verify_oidc_migration(session)`

Verifies that OIDC migrations completed successfully.

**Checks:**
- User table OIDC columns exist
- All 6 OIDC tables exist
- Product columns exist in OIDC tables

**Returns:**
```python
{
    'user_columns': bool,      # User OIDC columns exist
    'oidc_tables': bool,       # All OIDC tables exist
    'product_columns': bool,   # Product columns exist
    'success': bool,           # Overall success
    'details': [str]           # List of verification messages
}
```

Location: `cps/ub.py:892`

## Migration Logs

### Success Example

```
[2025-11-21 10:24:00,123]  INFO {ub.py:971} Starting database migration check
[2025-11-21 10:24:00,145]  DEBUG {ub.py:704} OIDC user columns already exist, skipping migration
[2025-11-21 10:24:00,156]  DEBUG {ub.py:783} Product columns in oidc_user_mapping already exist, skipping
[2025-11-21 10:24:00,167]  DEBUG {ub.py:827} Product configuration columns in oidc_config already exist, skipping
[2025-11-21 10:24:00,178]  INFO {ub.py:990} Database migration completed successfully
[2025-11-21 10:24:00,189]  DEBUG {ub.py:992} ✓ User OIDC columns exist
[2025-11-21 10:24:00,200]  DEBUG {ub.py:992} ✓ All OIDC tables exist
[2025-11-21 10:24:00,211]  DEBUG {ub.py:992} ✓ Product-based access control columns exist
```

### Migration Example (Fresh Install)

```
[2025-11-21 10:00:00,123]  INFO {ub.py:971} Starting database migration check
[2025-11-21 10:00:00,145]  INFO {ub.py:675} Created missing OIDC table: oidc_config
[2025-11-21 10:00:00,156]  INFO {ub.py:675} Created missing OIDC table: oidc_user_mapping
[2025-11-21 10:00:00,167]  INFO {ub.py:675} Created missing OIDC table: oidc_tokens
[2025-11-21 10:00:00,178]  INFO {ub.py:675} Created missing OIDC table: oidc_sessions
[2025-11-21 10:00:00,189]  INFO {ub.py:675} Created missing OIDC table: oidc_audit_log
[2025-11-21 10:00:00,200]  INFO {ub.py:675} Created missing OIDC table: oidc_product_mapping
[2025-11-21 10:00:00,211]  INFO {ub.py:707} Migrating user table to add OIDC columns
[2025-11-21 10:00:00,222]  DEBUG {ub.py:725} Added column 'oidc_enabled' to user table
[2025-11-21 10:00:00,233]  DEBUG {ub.py:725} Added column 'oidc_subject' to user table
[2025-11-21 10:00:00,244]  DEBUG {ub.py:725} Added column 'last_oidc_sync' to user table
[2025-11-21 10:00:00,255]  DEBUG {ub.py:725} Added column 'account_source' to user table
[2025-11-21 10:00:00,266]  INFO {ub.py:731} Successfully added OIDC columns to user table
[2025-11-21 10:00:00,277]  INFO {ub.py:785} Migrating oidc_user_mapping table to add product columns
[2025-11-21 10:00:00,288]  DEBUG {ub.py:802} Added column 'active_products' to oidc_user_mapping
[2025-11-21 10:00:00,299]  DEBUG {ub.py:802} Added column 'product_permissions' to oidc_user_mapping
[2025-11-21 10:00:00,310]  DEBUG {ub.py:802} Added column 'last_product_sync' to oidc_user_mapping
[2025-11-21 10:00:00,321]  INFO {ub.py:807} Successfully added product columns to oidc_user_mapping table
[2025-11-21 10:00:00,332]  INFO {ub.py:829} Migrating oidc_config table to add product configuration columns
[2025-11-21 10:00:00,343]  DEBUG {ub.py:846} Added column 'products_claim' to oidc_config
[2025-11-21 10:00:00,354]  DEBUG {ub.py:846} Added column 'enable_product_mapping' to oidc_config
[2025-11-21 10:00:00,365]  DEBUG {ub.py:846} Added column 'product_permission_mode' to oidc_config
[2025-11-21 10:00:00,376]  DEBUG {ub.py:846} Added column 'fallback_to_role_mapping' to oidc_config
[2025-11-21 10:00:00,387]  INFO {ub.py:852} Successfully added product configuration columns to oidc_config table
[2025-11-21 10:00:00,398]  INFO {ub.py:990} Database migration completed successfully
```

### Upgrade Example (Adding Product Columns to Existing OIDC)

```
[2025-11-21 11:00:00,123]  INFO {ub.py:971} Starting database migration check
[2025-11-21 10:00:00,145]  DEBUG {ub.py:704} OIDC user columns already exist, skipping migration
[2025-11-21 11:00:00,156]  INFO {ub.py:785} Migrating oidc_user_mapping table to add product columns
[2025-11-21 11:00:00,167]  DEBUG {ub.py:802} Added column 'active_products' to oidc_user_mapping
[2025-11-21 11:00:00,178]  DEBUG {ub.py:802} Added column 'product_permissions' to oidc_user_mapping
[2025-11-21 11:00:00,189]  DEBUG {ub.py:802} Added column 'last_product_sync' to oidc_user_mapping
[2025-11-21 11:00:00,200]  INFO {ub.py:807} Successfully added product columns to oidc_user_mapping table
[2025-11-21 11:00:00,211]  INFO {ub.py:829} Migrating oidc_config table to add product configuration columns
[2025-11-21 11:00:00,222]  DEBUG {ub.py:846} Added column 'products_claim' to oidc_config
[2025-11-21 11:00:00,233]  DEBUG {ub.py:846} Added column 'enable_product_mapping' to oidc_config
[2025-11-21 11:00:00,244]  DEBUG {ub.py:846} Added column 'product_permission_mode' to oidc_config
[2025-11-21 11:00:00,255]  DEBUG {ub.py:846} Added column 'fallback_to_role_mapping' to oidc_config
[2025-11-21 11:00:00,266]  INFO {ub.py:852} Successfully added product configuration columns to oidc_config table
[2025-11-21 11:00:00,277]  INFO {ub.py:990} Database migration completed successfully
```

## Troubleshooting

### Migration Fails on Startup

**Symptom:**
```
[ERROR] Database migration failed: [error details]
```

**Causes:**
1. Database file is read-only
2. Insufficient disk space
3. Database is locked by another process
4. Corrupted database

**Solutions:**

1. **Check database permissions:**
   ```bash
   ls -la app.db
   chmod 664 app.db
   chown calibre-web:calibre-web app.db
   ```

2. **Check disk space:**
   ```bash
   df -h
   ```

3. **Check for lock files:**
   ```bash
   lsof app.db
   killall -9 python3  # If necessary
   ```

4. **Backup and repair database:**
   ```bash
   cp app.db app.db.backup
   sqlite3 app.db "PRAGMA integrity_check;"
   ```

### Columns Already Exist Error

**Symptom:**
```
[DEBUG] Column 'oidc_enabled' might already exist: duplicate column name
```

**Expected:** This is normal behavior. The migration system checks each column individually and logs if it already exists. This is not an error.

### OIDC Module Not Available

**Symptom:**
```
[DEBUG] OIDC module not available, skipping OIDC table creation
```

**Cause:** OIDC module files are missing or have import errors.

**Solution:**
1. Verify OIDC module exists:
   ```bash
   ls -la cps/oidc/
   ```

2. Check for Python syntax errors:
   ```bash
   python3 -m py_compile cps/oidc/*.py
   ```

3. Verify dependencies installed:
   ```bash
   pip3 install authlib cryptography python-dateutil
   ```

### Migration Verification Fails

**Symptom:**
```
[WARNING] Database migration completed with warnings
[WARNING] ✗ Product columns missing
```

**Cause:** Migration ran but columns weren't created successfully.

**Solution:**

1. **Enable debug logging:**
   Edit `config.py` and set log level to DEBUG

2. **Check migration logs for errors**

3. **Manual verification:**
   ```bash
   sqlite3 app.db "PRAGMA table_info(oidc_user_mapping);"
   sqlite3 app.db "PRAGMA table_info(oidc_config);"
   ```

4. **Manual column addition (if needed):**
   ```sql
   -- For oidc_user_mapping
   ALTER TABLE oidc_user_mapping ADD COLUMN active_products TEXT;
   ALTER TABLE oidc_user_mapping ADD COLUMN product_permissions INTEGER;
   ALTER TABLE oidc_user_mapping ADD COLUMN last_product_sync DATETIME;

   -- For oidc_config
   ALTER TABLE oidc_config ADD COLUMN products_claim STRING DEFAULT 'products';
   ALTER TABLE oidc_config ADD COLUMN enable_product_mapping BOOLEAN DEFAULT 0;
   ALTER TABLE oidc_config ADD COLUMN product_permission_mode STRING DEFAULT 'replace';
   ALTER TABLE oidc_config ADD COLUMN fallback_to_role_mapping BOOLEAN DEFAULT 1;
   ```

## Manual Migration Verification

### Check All OIDC Tables Exist

```bash
sqlite3 app.db <<EOF
.tables
EOF
```

Expected output should include:
```
oidc_audit_log
oidc_config
oidc_product_mapping
oidc_sessions
oidc_tokens
oidc_user_mapping
```

### Check User Table OIDC Columns

```bash
sqlite3 app.db "PRAGMA table_info(user);" | grep oidc
```

Expected output:
```
30|oidc_enabled|Boolean|...
31|oidc_subject|String|...
32|last_oidc_sync|DateTime|...
33|account_source|String|...
```

### Check Product Columns

```bash
# Check oidc_user_mapping
sqlite3 app.db "PRAGMA table_info(oidc_user_mapping);" | grep product

# Check oidc_config
sqlite3 app.db "PRAGMA table_info(oidc_config);" | grep product
```

### Verify Migration Status

```python
# In Python console
from cps import ub
from cps.services.worker import WorkerThread

# Create session
session = ub.session
engine = session.bind

# Run verification
status = ub.verify_oidc_migration(session)
print(f"Success: {status['success']}")
for detail in status['details']:
    print(detail)
```

## Rollback (If Needed)

If you need to rollback OIDC migrations:

**WARNING:** This will delete all OIDC configuration and user mappings!

```bash
# Backup first!
cp app.db app.db.before_rollback

# Remove OIDC tables
sqlite3 app.db <<EOF
DROP TABLE IF EXISTS oidc_product_mapping;
DROP TABLE IF EXISTS oidc_audit_log;
DROP TABLE IF EXISTS oidc_sessions;
DROP TABLE IF EXISTS oidc_tokens;
DROP TABLE IF EXISTS oidc_user_mapping;
DROP TABLE IF EXISTS oidc_config;
EOF

# Remove OIDC columns from user table
# Note: SQLite doesn't support DROP COLUMN easily
# Best approach: restore from backup or recreate user table
```

## Best Practices

1. **Always backup before upgrading:**
   ```bash
   cp app.db app.db.$(date +%Y%m%d_%H%M%S)
   ```

2. **Test upgrades in staging environment first**

3. **Monitor logs during first startup after upgrade**

4. **Verify migration status:**
   - Check startup logs for "Database migration completed successfully"
   - Check all verification checkmarks (✓)

5. **Keep backups for at least 30 days**

## Migration Safety Features

✅ **Idempotent**: Safe to run multiple times
✅ **Non-destructive**: Never deletes data
✅ **Column-by-column**: Individual error handling
✅ **Transaction rollback**: Automatic rollback on failure
✅ **Comprehensive logging**: Debug, info, warning, error levels
✅ **Verification**: Post-migration verification
✅ **Graceful degradation**: Continues even if optional migrations fail

## Support

If you encounter migration issues:

1. Check logs for specific error messages
2. Verify database file permissions
3. Ensure disk space available
4. Check this documentation for troubleshooting steps
5. Report issues with full logs to GitHub: https://github.com/janeczku/calibre-web/issues
