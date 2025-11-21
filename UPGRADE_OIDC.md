# Upgrading to OIDC Support

This guide covers upgrading your existing Calibre-Web installation to support OIDC/WHMCS authentication.

## Overview

The OIDC feature adds:
- ✅ Single Sign-On (SSO) with WHMCS
- ✅ Automatic user provisioning
- ✅ Real-time user synchronization via webhooks
- ✅ Role mapping from WHMCS to Calibre-Web
- ✅ Comprehensive audit logging

## Pre-Upgrade Checklist

Before upgrading, ensure you have:

- [ ] **Backup your database** (very important!)
  ```bash
  cp /path/to/calibre-web/app.db /path/to/calibre-web/app.db.backup
  ```

- [ ] **Note your current branch/version**
  ```bash
  cd /path/to/calibre-web
  git branch
  git log -1 --oneline
  ```

- [ ] **Verify Python dependencies are up to date**
  ```bash
  pip list | grep -E "(Flask|SQLAlchemy|werkzeug)"
  ```

- [ ] **Ensure WHMCS is configured for OAuth**
  - You'll need WHMCS admin access
  - WHMCS should be accessible over HTTPS
  - You'll need to create an OAuth client

- [ ] **Plan for downtime** (5-10 minutes recommended)
  - Schedule during low usage period
  - Notify users if necessary

## Upgrade Steps

### Step 1: Switch to OIDC Branch

```bash
# Navigate to your Calibre-Web installation
cd /path/to/calibre-web

# Fetch latest changes
git fetch origin

# Switch to OIDC branch
git checkout OIDC

# Pull latest changes
git pull origin OIDC
```

**Verify the branch:**
```bash
git branch --show-current
# Should output: OIDC
```

### Step 2: Install Dependencies

The OIDC feature requires the `authlib` library for OAuth/OIDC support.

```bash
# Install/upgrade dependencies
pip install -r requirements.txt

# Verify authlib is installed
pip show authlib
```

**Expected output:**
```
Name: Authlib
Version: 1.3.x
Summary: The ultimate Python library in building OAuth and OpenID Connect servers and clients.
```

### Step 3: Stop Calibre-Web

**Important:** The application must be stopped during database migration to prevent conflicts.

**For systemd (most common):**
```bash
sudo systemctl stop calibre-web
sudo systemctl status calibre-web  # Verify it's stopped
```

**For Docker:**
```bash
docker stop calibre-web
# Or if using docker-compose
docker-compose stop
```

**For manual/screen sessions:**
```bash
# Find the process
ps aux | grep calibre-web

# Kill it (replace PID with actual process ID)
kill <PID>
```

### Step 4: Run Database Migration

**Important:** This step creates new tables and adds columns to your database.

#### Option A: Using the Migration Script (Recommended)

```bash
# Navigate to Calibre-Web root
cd /path/to/calibre-web

# Run migration script
python migrate_oidc.py
```

**Expected output:**
```
======================================================================
  Calibre-Web OIDC Database Migration
======================================================================

🔍 Checking environment...
✅ Environment check passed

📦 Importing Calibre-Web modules...
   ✓ Database session imported
   ✓ Migration functions imported
   ✓ OIDC models imported
✅ All modules imported successfully

🔌 Testing database connection...
✅ Database connection successful

📊 Current database state:
   ✗ oidc_config              NOT FOUND
   ✗ oidc_user_mapping        NOT FOUND
   ✗ oidc_tokens              NOT FOUND
   ✗ oidc_sessions            NOT FOUND
   ✗ oidc_audit_log           NOT FOUND

   User table OIDC columns:
   ✗ oidc_enabled
   ✗ oidc_subject
   ✗ last_oidc_sync
   ✗ account_source

======================================================================
🚀 Starting OIDC database migration...
======================================================================

⏳ Running migration...
✅ Migration completed successfully!
   All OIDC tables and columns created successfully

======================================================================
📊 Final database state:
======================================================================
   ✓ oidc_config              EXISTS (0 rows)
   ✓ oidc_user_mapping        EXISTS (0 rows)
   ✓ oidc_tokens              EXISTS (0 rows)
   ✓ oidc_sessions            EXISTS (0 rows)
   ✓ oidc_audit_log           EXISTS (0 rows)

   User table OIDC columns:
   ✓ oidc_enabled
   ✓ oidc_subject
   ✓ last_oidc_sync
   ✓ account_source

======================================================================
✅ Migration script completed successfully!
======================================================================
```

#### Option B: Dry Run First (Recommended for Production)

Preview changes before applying:

```bash
python migrate_oidc.py --dry-run
```

This shows what would be done without making any changes.

#### Option C: Via Python Console

If you prefer manual control:

```bash
cd /path/to/calibre-web
python

>>> from cps import ub
>>> from cps.oidc.migration import upgrade_database
>>> success, message = upgrade_database(ub.session)
>>> print(f"Migration {'succeeded' if success else 'failed'}: {message}")
>>> exit()
```

### Step 5: Verify Migration

Verify the tables were created:

```bash
# For SQLite (default)
sqlite3 /path/to/calibre-web/app.db ".tables" | grep oidc

# Should show:
# oidc_audit_log   oidc_sessions    oidc_user_mapping
# oidc_config      oidc_tokens
```

Or re-run the migration script to check status:
```bash
python migrate_oidc.py --dry-run
# Will show ✓ for existing tables
```

### Step 6: Start Calibre-Web

```bash
# For systemd
sudo systemctl start calibre-web
sudo systemctl status calibre-web

# For Docker
docker start calibre-web
# Or
docker-compose up -d

# Verify logs for errors
tail -f /var/log/calibre-web/calibre-web.log
```

**Check for startup errors:**
- Look for OIDC module import errors
- Verify database tables loaded correctly
- Confirm web interface is accessible

### Step 7: Configure OIDC

#### 7.1: Configure WHMCS OAuth Client

1. Log into WHMCS as administrator
2. Navigate to: **System Settings → API & Integrations → OAuth**
3. Click **Create New OAuth Credential**
4. Fill in:
   - **Name:** Calibre-Web
   - **Client ID:** `calibre-web` (or custom)
   - **Client Secret:** (generate a strong secret)
   - **Redirect URIs:** `https://your-calibre-domain.com/oidc/callback`
   - **Allowed Scopes:** `openid profile email roles`
5. Save and copy the Client ID and Client Secret

**Important Notes:**
- Use HTTPS for production (required for OIDC security)
- Keep Client Secret secure - treat it like a password
- The Redirect URI must match exactly (trailing slash matters!)

#### 7.2: Configure Calibre-Web

1. Log into Calibre-Web as **admin**
2. Navigate to: **Admin Panel → OIDC Configuration**
   (URL: `https://your-calibre-domain.com/admin/oidc-config`)

3. Fill in **Provider Configuration**:
   - **Issuer URL:** `https://your-whmcs-domain.com`
   - Click **"Discover Configuration"** button
     - This auto-fills: Authorization, Token, UserInfo, and JWKS endpoints
     - If discovery fails, manually enter endpoints from WHMCS

4. Fill in **Client Credentials**:
   - **Client ID:** (from WHMCS)
   - **Client Secret:** (from WHMCS)
   - **Redirect URI:** Should auto-fill to `https://your-calibre-domain.com/oidc/callback`
   - **Scopes:** `openid profile email roles` (default)

5. Configure **User Provisioning**:
   - ☑️ **Automatically create users on first login** (recommended)
   - ☑️ **Update user information on each login** (optional)
   - **Default Role:** Choose default permissions for new users

6. Configure **Role Mapping** (JSON):
   ```json
   {
     "admin": 2047,
     "user": 260,
     "guest": 256
   }
   ```

   **Role Values Reference:**
   - `2047` = Admin (all permissions)
   - `260` = User + Download + Viewer
   - `256` = Viewer only
   - `4` = Download only

   See admin panel for complete role values.

7. (Optional) Configure **Webhooks**:
   - ☑️ **Enable WHMCS Webhooks**
   - **Webhook Secret:** (generate strong secret)
   - Copy the Webhook URL shown
   - Configure in WHMCS (see Step 7.3)

8. Click **"Test Connection"** to verify configuration

9. ☑️ **Enable OIDC Authentication**

10. Click **"Save Configuration"**

#### 7.3: Configure WHMCS Webhooks (Optional)

For real-time user synchronization:

1. In WHMCS: **System Settings → Automation Settings → Webhooks**
2. Click **Add New Webhook**
3. Fill in:
   - **Webhook URL:** (from Calibre-Web OIDC config)
   - **Events:** Select:
     - ☑️ `user.created`
     - ☑️ `user.updated`
     - ☑️ `user.deleted`
     - ☑️ `user.role_changed`
   - **Secret:** (same as in Calibre-Web config)
4. Save webhook

### Step 8: Test OIDC Login

1. **Log out** of Calibre-Web
2. Go to login page: `https://your-calibre-domain.com/login`
3. You should see: **"Sign in with WHMCS"** button
4. Click the button
5. You'll be redirected to WHMCS login
6. Log in with WHMCS credentials
7. Authorize access (first time only)
8. You'll be redirected back to Calibre-Web and logged in

**Troubleshooting:**
- If button doesn't appear: Check OIDC is enabled in config
- If redirect fails: Verify redirect URI matches exactly
- Check logs: `/var/log/calibre-web/calibre-web.log`
- Review audit logs: Admin Panel → OIDC Audit Logs

### Step 9: Verify User Provisioning

1. Log into Calibre-Web as admin
2. Navigate to: **Admin Panel → OIDC Users**
3. Verify your test user appears with:
   - Username from WHMCS
   - Email from WHMCS
   - OIDC Subject ID
   - Login count = 1
   - Link status = active

## Post-Upgrade Tasks

### 1. Test Different User Roles

Create test users in WHMCS with different roles and verify:
- [ ] Admin role gets full permissions (role value 2047)
- [ ] User role gets appropriate permissions (role value 260)
- [ ] Guest role gets limited permissions (role value 256)
- [ ] Custom roles map correctly

### 2. Review Security Settings

- [ ] **HTTPS only** - Disable HTTP in production
- [ ] **Strong secrets** - Client Secret and Webhook Secret are complex
- [ ] **Firewall rules** - Ensure WHMCS can reach webhook endpoint
- [ ] **Session timeout** - Configure appropriate timeout in Calibre-Web
- [ ] **Token encryption** - Verify tokens are encrypted at rest (automatic)

### 3. Configure Monitoring

- [ ] Set up log monitoring for OIDC errors
- [ ] Create alerts for failed login attempts
- [ ] Monitor webhook delivery failures
- [ ] Review audit logs regularly

### 4. Document for Your Team

- [ ] Document the OIDC login flow for users
- [ ] Create troubleshooting guide
- [ ] Document role mapping for your organization
- [ ] Note webhook secret location (secure!)

### 5. Plan User Migration

For existing local users:
- [ ] Email users about new OIDC login option
- [ ] Provide WHMCS account creation instructions
- [ ] Plan timeline for disabling local logins (if desired)
- [ ] Test account linking by email (existing users with same email)

## Rollback Procedure

If you need to rollback the OIDC changes:

### 1. Switch Back to Previous Branch

```bash
cd /path/to/calibre-web
git checkout main  # Or your previous branch
pip install -r requirements.txt
```

### 2. Option A: Keep OIDC Tables (Recommended)

Just disable OIDC in the config - tables remain but aren't used. This allows easy re-enabling later.

### 2. Option B: Remove OIDC Tables (Complete Rollback)

**Warning: This deletes all OIDC data (users, tokens, audit logs)**

```bash
python migrate_oidc.py --force
# Type 'DELETE' when prompted
```

Or manually:
```bash
sqlite3 /path/to/calibre-web/app.db

DROP TABLE IF EXISTS oidc_config;
DROP TABLE IF EXISTS oidc_user_mapping;
DROP TABLE IF EXISTS oidc_tokens;
DROP TABLE IF EXISTS oidc_sessions;
DROP TABLE IF EXISTS oidc_audit_log;

-- Remove columns from user table (SQLite doesn't support DROP COLUMN easily)
-- These columns will remain but be unused

.exit
```

### 3. Restart Calibre-Web

```bash
sudo systemctl restart calibre-web
```

## Troubleshooting

### Migration Issues

**Error: "Cannot connect to database"**
- Ensure Calibre-Web is stopped
- Check database file permissions
- Verify database path is correct

**Error: "Table already exists"**
- This is normal on re-run (migration is idempotent)
- Use `--dry-run` to check current state

**Error: "Module import failed"**
- Run: `pip install -r requirements.txt`
- Verify authlib version: `pip show authlib`

### OIDC Login Issues

**Button doesn't appear on login page**
- Check OIDC is enabled: Admin → OIDC Config
- Verify templates updated: `cps/templates/login.html` should have OIDC button
- Clear browser cache

**Redirect fails / Invalid redirect_uri**
- Redirect URI must match EXACTLY between WHMCS and Calibre-Web
- Check trailing slashes
- Verify HTTPS vs HTTP

**"Invalid client_id" or "Invalid client_secret"**
- Double-check credentials copied correctly from WHMCS
- No extra spaces or newlines
- Re-enter secrets in Calibre-Web config

**User not created on first login**
- Check auto-provisioning is enabled
- Verify user has required claims (sub, email)
- Check audit logs for specific error

### Webhook Issues

**Webhook not triggering**
- Verify webhook URL is accessible from WHMCS server
- Check webhook secret matches
- Review WHMCS webhook logs
- Test with: `curl -X POST https://your-calibre-domain.com/oidc/webhook`

**"Invalid signature" error**
- Webhook secret mismatch
- Check for extra spaces when copying secret

## Getting Help

### Log Files

Check these log files for errors:

```bash
# Calibre-Web logs
tail -f /var/log/calibre-web/calibre-web.log

# System logs (if using systemd)
journalctl -u calibre-web -f

# OIDC-specific errors will be tagged with [OIDC] prefix
```

### Audit Logs

Web UI: **Admin Panel → OIDC Audit Logs**

Shows:
- All login attempts (success/failure)
- User provisioning events
- Webhook events
- Error messages

### Support Resources

- **Documentation:** `/cps/oidc/README.md`
- **GitHub Issues:** [Calibre-Web GitHub](https://github.com/janeczku/calibre-web/issues)
- **OIDC Spec:** [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)

## Security Considerations

### Production Deployment

- ✅ **Always use HTTPS** in production (OIDC requires TLS)
- ✅ **Encrypt secrets at rest** (automatic with this implementation)
- ✅ **Rotate secrets periodically** (every 90 days recommended)
- ✅ **Monitor audit logs** for suspicious activity
- ✅ **Use strong webhook secrets** (32+ characters random)
- ✅ **Keep authlib updated** (`pip install --upgrade authlib`)
- ✅ **Backup database** before upgrades

### Token Management

- Access tokens stored encrypted (Fernet)
- Refresh tokens encrypted
- ID tokens encrypted
- Tokens auto-refresh before expiration
- Token deletion on logout

### Compliance

- ✅ **Audit logs** - Complete authentication trail for compliance
- ✅ **GDPR** - User data can be deleted via OIDC unlinking
- ✅ **Role-based access** - Granular permission control
- ✅ **Secure sessions** - One-time use, 10-minute expiration

## FAQ

**Q: Can I use OIDC alongside local authentication?**
A: Yes, users can choose either login method. OIDC-linked accounts can be unlinked to revert to local auth.

**Q: What happens to existing users?**
A: Existing users are not affected. They can continue using local login or link to OIDC via email matching.

**Q: Can I disable local authentication entirely?**
A: Not currently. This feature may be added in the future. For now, both methods remain available.

**Q: Is OIDC required for all users?**
A: No, it's optional. Users can choose their login method.

**Q: What OIDC providers are supported?**
A: Currently WHMCS. The implementation follows OpenID Connect Core 1.0 spec, so other providers could be added with minimal changes.

**Q: How do I migrate existing users to OIDC?**
A: Users with matching email addresses will be automatically linked on first OIDC login. Manual unlinking/relinking is available via admin panel.

**Q: Can I customize the role mapping?**
A: Yes, role mapping is fully configurable via JSON in the admin panel. You can map any WHMCS role to any Calibre-Web permission combination.

**Q: Is the migration reversible?**
A: Yes, you can rollback to the previous branch. OIDC tables can remain (disabled) or be removed with `--force` flag.

---

**Last Updated:** 2025-11-21
**OIDC Version:** 1.0.0
**Minimum Calibre-Web Version:** OIDC branch
