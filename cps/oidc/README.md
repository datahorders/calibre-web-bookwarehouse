# OIDC/WHMCS Integration for Calibre-Web

This module provides OpenID Connect (OIDC) authentication integration with WHMCS as the identity provider, enabling centralized user management.

## Features

### ✅ Core Authentication
- **Authorization Code Flow with PKCE (S256)** - Secure OAuth 2.0 flow
- **State Parameter** - CSRF protection
- **Nonce Validation** - Replay attack prevention
- **JWT Validation** - ID token signature verification with JWKS
- **Token Refresh** - Automatic access token refresh

### ✅ User Management
- **Automatic User Provisioning** - Create users on first OIDC login
- **User Sync** - Update user info on each login (configurable)
- **Email-based Linking** - Link existing users by email
- **Role Mapping** - Map WHMCS roles to Calibre-Web permissions
- **Account Unlinking** - Revert to local authentication

### ✅ Webhook Support
- **Real-time Sync** - user.created, user.updated, user.deleted events
- **Role Changes** - user.role_changed event handling
- **HMAC Validation** - Secure webhook signature verification

### ✅ Security
- **Token Encryption** - Fernet encryption for tokens at rest
- **Secret Encryption** - Encrypted client secrets and webhook secrets
- **Audit Logging** - Complete audit trail for compliance
- **Session Management** - One-time use OIDC sessions with expiration

### ✅ Administration
- **Web UI** - Admin panel for OIDC configuration
- **Auto-discovery** - Fetch endpoints from .well-known/openid-configuration
- **Connection Testing** - Test OIDC configuration before enabling
- **User Management** - View and manage OIDC users
- **Audit Logs** - View authentication events with pagination

## Architecture

```
cps/oidc/
├── __init__.py              # Module initialization
├── models.py                # SQLAlchemy database models
├── migration.py             # Database migration script
├── config.py                # Configuration management
├── client.py                # OIDC client (authlib)
├── token_manager.py         # Token storage and encryption
├── user_provisioning.py     # User creation/update logic
├── role_mapper.py           # Role mapping WHMCS → Calibre
├── webhooks.py              # WHMCS webhook handler
└── README.md                # This file

cps/oidc_blueprint.py        # Flask routes for OIDC auth
cps/admin.py                 # Admin configuration routes (appended)
cps/main.py                  # Blueprint registration
```

## Database Schema

### Tables Created
- `oidc_config` - Provider configuration
- `oidc_user_mapping` - OIDC subject → User mapping
- `oidc_tokens` - Encrypted token storage
- `oidc_sessions` - PKCE session tracking
- `oidc_audit_log` - Authentication audit trail

### User Table Extensions
- `oidc_enabled` (BOOLEAN) - OIDC status
- `oidc_subject` (VARCHAR) - OIDC 'sub' claim
- `last_oidc_sync` (DATETIME) - Last sync timestamp
- `account_source` (VARCHAR) - Auth method (local/oidc/oauth/ldap)

## Installation & Upgrade

### Prerequisites

- Calibre-Web installation on OIDC branch
- Database backup (recommended)
- Application stopped during migration

### Quick Start

**Option 1: Standalone Migration Script (Recommended)**

```bash
# Stop Calibre-Web first
sudo systemctl stop calibre-web

# Run migration from Calibre-Web root directory
cd /path/to/calibre-web
python migrate_oidc.py

# Start Calibre-Web
sudo systemctl start calibre-web
```

**Option 2: Via Admin UI**

1. Start Calibre-Web
2. Login as admin
3. Navigate to Admin Panel
4. POST to `/admin/oidc-migrate`

**Option 3: Python Console**

```python
from cps import ub
from cps.oidc.migration import upgrade_database

success, message = upgrade_database(ub.session)
print(f"Migration {'succeeded' if success else 'failed'}: {message}")
```

### Migration Script Options

```bash
# Preview changes without applying
python migrate_oidc.py --dry-run

# Reset OIDC tables (destroys existing data)
python migrate_oidc.py --force

# Show help
python migrate_oidc.py --help
```

The migration script is **idempotent** - safe to run multiple times.

## Configuration

After running the database migration, configure OIDC authentication:

### 1. Configure WHMCS OIDC Provider

In WHMCS Admin Panel:
1. System Settings → OAuth Providers
2. Add OAuth Provider:
   - Client ID: `calibre-web`
   - Client Secret: (generate secure secret)
   - Redirect URI: `https://your-calibre.com/oidc/callback`
   - Scopes: `openid profile email roles`

### 2. Configure Calibre-Web

Admin Panel → OIDC Configuration (`/admin/oidc-config`):

```
Issuer URL: https://your-whmcs.com
Client ID: calibre-web
Client Secret: (from WHMCS)
Redirect URI: https://your-calibre.com/oidc/callback

Click "Discover Configuration" to auto-fill endpoints
```

### 3. Configure Role Mapping

Map WHMCS roles to Calibre-Web permissions:

```json
{
  "admin": 2047,
  "user": 260,
  "guest": 256
}
```

Role values are bit-flags from `cps/constants.py`:
- ROLE_ADMIN = 1
- ROLE_DOWNLOAD = 2
- ROLE_VIEWER = 256
- etc.

### 4. Enable OIDC

Check "Enable OIDC Authentication" and save.

## Usage

### User Login Flow

1. User clicks "Sign in with WHMCS" on login page
2. Redirected to WHMCS for authentication
3. User authenticates with WHMCS credentials
4. Redirected back to Calibre-Web with authorization code
5. Calibre-Web exchanges code for tokens
6. User account created/updated automatically
7. User logged in and redirected to home or original page

### Admin Tasks

**View OIDC Users**: `/admin/oidc-users`
**View Audit Logs**: `/admin/oidc-audit`
**Test Configuration**: `/admin/oidc-test` (AJAX endpoint)
**Unlink User**: `/admin/oidc-user/<id>/unlink` (POST)

### Webhook Configuration

In WHMCS:
1. System Settings → API Webhooks
2. Add webhook:
   - URL: `https://your-calibre.com/oidc/webhook`
   - Events: user.created, user.updated, user.deleted, user.role_changed
   - Secret: (same as webhook secret in Calibre-Web config)

## API Endpoints

### Authentication
- `GET /oidc/login` - Initiate OIDC login
- `GET /oidc/callback` - OAuth callback handler
- `POST /oidc/logout` - Logout and end OIDC session
- `POST /oidc/unlink` - Unlink OIDC account

### Webhooks
- `POST /oidc/webhook` - WHMCS webhook endpoint

### Admin
- `GET/POST /admin/oidc-config` - Configuration management
- `POST /admin/oidc-discover` - Discover OIDC endpoints
- `POST /admin/oidc-test` - Test OIDC connection
- `GET /admin/oidc-users` - List OIDC users
- `POST /admin/oidc-user/<id>/unlink` - Unlink user (admin)
- `GET /admin/oidc-audit` - View audit logs
- `POST /admin/oidc-migrate` - Run database migration

## Security Considerations

### Token Security
- Access/refresh/ID tokens encrypted with Fernet
- Encryption key derived from `config.config_calibre_uuid`
- Tokens never stored in plaintext

### Session Security
- OIDC sessions expire after 10 minutes
- One-time use sessions (marked as used after callback)
- State parameter prevents CSRF attacks
- Nonce prevents replay attacks

### Webhook Security
- HMAC-SHA256 signature validation
- Configurable webhook secret
- Rejects unsigned webhooks

### HTTPS Requirements
- OIDC requires HTTPS in production
- Can be disabled for development only
- WHMCS endpoints should use HTTPS

## Troubleshooting

### "OIDC configuration is invalid"
- Run auto-discovery to fetch endpoints
- Verify issuer URL is accessible
- Check client_id and client_secret

### "Failed to exchange authorization code"
- Verify redirect_uri matches WHMCS configuration exactly
- Check client_secret is correct
- Ensure PKCE is enabled in WHMCS

### "ID token validation failed"
- JWKS endpoint must be accessible
- Check system time is synchronized
- Verify issuer URL matches token issuer

### "User not provisioned"
- Check auto-provisioning is enabled
- Verify user has required claims (sub, email)
- Check role mapping configuration

### Webhook not working
- Verify webhook URL is accessible from WHMCS
- Check webhook secret matches
- View audit logs for webhook events
- Check WHMCS webhook logs

## Development

### Running Tests
```bash
# TODO: Add tests
pytest tests/test_oidc.py
```

### Debugging
Enable debug logging in Calibre-Web config:
```python
log_level = logging.DEBUG
```

View logs:
```bash
tail -f /var/log/calibre-web/calibre-web.log
```

## Dependencies

- **Authlib >= 1.3.0** - OIDC client library
- **cryptography >= 39.0.0** - Token encryption (Fernet)
- **requests** - HTTP client
- **SQLAlchemy** - Database ORM
- **Flask** - Web framework
- **Flask-Login** - Session management

## License

This module is part of Calibre-Web and is licensed under the GNU General Public License v3.0.

## Contributing

When contributing to this module:
1. Follow existing code style
2. Add tests for new features
3. Update this README
4. Run security audit for auth changes
5. Test with real WHMCS instance

## Support

For issues and questions:
- GitHub Issues: https://github.com/janeczku/calibre-web/issues
- Documentation: https://github.com/janeczku/calibre-web/wiki

---

**Status**: Production Ready (Pending UI Templates)
**Version**: 1.0.0
**Last Updated**: 2025-11-21
