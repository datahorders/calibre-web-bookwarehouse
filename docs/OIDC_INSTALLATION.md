# OIDC/WHMCS Installation Guide for Calibre-Web

Complete guide for setting up OpenID Connect (OIDC) authentication with WHMCS integration in Calibre-Web.

## Table of Contents

- [Overview](#overview)
- [Prerequisites](#prerequisites)
- [Part 1: WHMCS Configuration](#part-1-whmcs-configuration)
- [Part 2: Calibre-Web Configuration](#part-2-calibre-web-configuration)
- [Part 3: Testing the Integration](#part-3-testing-the-integration)
- [Part 4: Role Mapping](#part-4-role-mapping)
- [Part 5: Product-Based Access Control](#part-5-product-based-access-control)
- [Part 6: Troubleshooting](#part-6-troubleshooting)
- [Security Considerations](#security-considerations)
- [Advanced Configuration](#advanced-configuration)

---

## Overview

This integration allows users to authenticate to Calibre-Web using their WHMCS account credentials. When enabled:

- Users can log in with "Login with WHMCS" button
- New users are automatically created in Calibre-Web
- User information is synced from WHMCS on each login
- WHMCS roles are mapped to Calibre-Web permissions
- **WHMCS products/subscriptions control access levels** (NEW!)
- Existing accounts can be linked to WHMCS accounts
- Automatic permission updates based on product status

### Architecture

```
User Browser → Calibre-Web → WHMCS OAuth2 Server
                     ↓
              [User Provisioning]
                     ↓
           [Role + Product Mapping]
                     ↓
              Calibre-Web Database
                     ↓
            [Permission Calculation]
```

---

## Prerequisites

### System Requirements

- Calibre-Web version with OIDC support
- Python 3.8 or higher
- WHMCS 8.x or higher with OAuth2 enabled
- HTTPS enabled (required for production)

### Python Dependencies

The following dependencies are required:

```bash
pip install authlib cryptography
```

These should be automatically installed with Calibre-Web.

### WHMCS Requirements

- WHMCS administrator access
- OAuth2 Server module enabled in WHMCS
- Ability to create OAuth2 clients
- HTTPS enabled on WHMCS instance

---

## Part 1: WHMCS Configuration

### Step 1: Enable OAuth2 Server in WHMCS

1. Log in to **WHMCS Admin Panel**
2. Navigate to **Setup → General Settings → Security**
3. Scroll to **OAuth2 Server** section
4. Enable **"Enable OAuth2 Server"**
5. Click **Save Changes**

### Step 2: Create OAuth2 Client for Calibre-Web

1. Navigate to **Setup → Staff Management → API Credentials**
2. Click **Create API Credential**
3. Select **OAuth2 Client** type
4. Fill in the details:

   **Basic Information:**
   ```
   Name: Calibre-Web OIDC Integration
   Description: OpenID Connect integration for Calibre-Web ebook library
   Client Type: Confidential
   ```

   **Redirect URIs:**
   ```
   https://your-calibre-domain.com/oidc/callback
   https://your-calibre-domain.com/oidc/redirect
   ```

   ⚠️ **Important**:
   - Use HTTPS in production
   - The redirect URI must exactly match what you'll configure in Calibre-Web
   - Include both URIs for compatibility

   **Scopes:** (Select all)
   ```
   ✓ openid
   ✓ profile
   ✓ email
   ✓ roles (if available)
   ```

   **Grant Types:**
   ```
   ✓ Authorization Code
   ✓ Refresh Token
   ```

4. Click **Create**

### Step 3: Note Your OAuth2 Credentials

After creation, WHMCS will display:

```
Client ID: whmcs_xxxxxxxxxxxxxxxxxxxx
Client Secret: secret_yyyyyyyyyyyyyyyyyyyy
```

⚠️ **Save these securely!** The client secret is only shown once.

### Step 4: Verify WHMCS OpenID Configuration

Test that WHMCS OIDC discovery is working:

```bash
curl https://your-whmcs-domain.com/.well-known/openid-configuration
```

Expected response:
```json
{
  "issuer": "https://your-whmcs-domain.com",
  "authorization_endpoint": "https://your-whmcs-domain.com/oauth/authorize",
  "token_endpoint": "https://your-whmcs-domain.com/oauth/token",
  "userinfo_endpoint": "https://your-whmcs-domain.com/oauth/userinfo",
  "jwks_uri": "https://your-whmcs-domain.com/.well-known/jwks.json",
  "scopes_supported": ["openid", "profile", "email", "roles"],
  ...
}
```

### Step 5: Configure WHMCS User Roles (Optional)

If you want role-based access control:

1. Navigate to **Setup → Staff Management → Administrator Roles**
2. Ensure roles are properly defined:
   - **Admin**: Full administrative access
   - **Staff**: Support staff access
   - **Client**: Regular customer (default)

These roles will be mapped to Calibre-Web permissions.

---

## Part 2: Calibre-Web Configuration

### Step 1: Access OIDC Configuration Page

1. Log in to Calibre-Web as an **administrator**
2. Navigate to **Admin → Authentication → OIDC Configuration**
3. Or directly access: `https://your-calibre-domain.com/admin/oidc/config`

### Step 2: Configure OIDC Provider Settings

Fill in the configuration form:

#### Basic Settings

| Field | Value | Description |
|-------|-------|-------------|
| **Provider Name** | `WHMCS` | Display name for the provider |
| **Enabled** | `☑` | Enable OIDC authentication |
| **Issuer URL** | `https://your-whmcs-domain.com` | Your WHMCS base URL (no trailing slash) |

#### Client Credentials

| Field | Value | Description |
|-------|-------|-------------|
| **Client ID** | `whmcs_xxxxxxxxxxxxxxxxxxxx` | From WHMCS OAuth2 client |
| **Client Secret** | `secret_yyyyyyyyyyyyyyyyyyyy` | From WHMCS OAuth2 client (encrypted in database) |

#### Redirect URIs

| Field | Value | Description |
|-------|-------|-------------|
| **Redirect URI** | `https://your-calibre-domain.com/oidc/callback` | Must match WHMCS configuration |
| **Post Logout Redirect URI** | `https://your-calibre-domain.com/` | Where to redirect after logout |

#### Scopes

Default scopes (space-separated):
```
openid profile email roles
```

#### User Provisioning

| Setting | Recommended | Description |
|---------|-------------|-------------|
| **Auto-provision Users** | `☑` | Automatically create users on first login |
| **Update User on Login** | `☑` | Update user info from WHMCS on each login |

#### Claim Mapping

| Field | Value | Description |
|-------|-------|-------------|
| **Username Claim** | `preferred_username` | WHMCS username field |
| **Email Claim** | `email` | WHMCS email field |
| **Name Claim** | `name` | WHMCS display name field |
| **Roles Claim** | `roles` | WHMCS roles array field |

#### Security Settings

| Setting | Recommended | Description |
|---------|-------------|-------------|
| **Require HTTPS** | `☑` | Enforce HTTPS (disable only for testing) |
| **Token Endpoint Auth Method** | `client_secret_post` | How to authenticate to token endpoint |

### Step 3: Discover Endpoints

1. Click **"Discover Configuration"** button
2. Calibre-Web will fetch OIDC endpoints from WHMCS
3. Verify endpoints are populated:
   - Authorization Endpoint
   - Token Endpoint
   - UserInfo Endpoint
   - JWKS URI
   - End Session Endpoint

### Step 4: Configure Role Mapping

Map WHMCS roles to Calibre-Web permissions:

1. Scroll to **Role Mapping Configuration**
2. Add mappings:

   | WHMCS Role | Calibre-Web Role | Permissions |
   |------------|------------------|-------------|
   | `admin` | Admin (15) | All permissions |
   | `staff` | User Management (7) | User admin + uploads |
   | `client` | Basic User (0) | View books only |

3. Set **Default Role**: `0` (Basic User)
   - This role is assigned to users without recognized roles

#### Role Mapping JSON Example

```json
{
  "admin": 15,
  "staff": 7,
  "client": 0
}
```

**Calibre-Web Role Values:**
- `0`: No special permissions (read-only)
- `1`: Upload books
- `2`: Edit metadata
- `4`: Delete books
- `7`: Upload + Edit + Delete
- `15`: All permissions (admin)

Roles can be combined using bitwise OR (e.g., `1|2|4 = 7`).

### Step 5: Save Configuration

1. Click **"Save Configuration"** button
2. Verify success message: "Configuration saved successfully"
3. Configuration is now encrypted and stored in database

### Step 6: Test Configuration (Optional but Recommended)

1. Click **"Test Login"** button (if available)
2. Or manually test by logging out and clicking "Login with WHMCS"

---

## Part 3: Testing the Integration

### Test 1: Login Flow

1. **Log out** of Calibre-Web
2. On the login page, click **"Login with WHMCS"** button
3. You should be redirected to WHMCS login page
4. Log in with WHMCS credentials
5. Authorize Calibre-Web if prompted
6. You should be redirected back to Calibre-Web and logged in

### Test 2: Verify User Creation

1. Log in to Calibre-Web as administrator
2. Navigate to **Admin → Users**
3. Find the newly created user
4. Verify user attributes:
   - Username matches WHMCS username
   - Email matches WHMCS email
   - Account Source shows "oidc"
   - OIDC Enabled is checked

### Test 3: Test Role Mapping

1. Log in with WHMCS admin account
2. Verify admin permissions are granted
3. Log in with WHMCS client account
4. Verify basic user permissions only

### Test 4: Test User Update

1. Change email in WHMCS
2. Log out and log back into Calibre-Web
3. Verify email updated in Calibre-Web

### Test 5: Verify Audit Log

1. Navigate to **Admin → Authentication → OIDC Audit Logs**
2. Verify login events are logged with:
   - Event type (login/logout/provision)
   - Success status
   - IP address
   - User agent
   - Timestamp

---

## Part 4: Role Mapping

### Understanding Calibre-Web Roles

Calibre-Web uses bitwise flags for permissions:

| Bit | Value | Permission |
|-----|-------|------------|
| 0 | 1 | Upload books |
| 1 | 2 | Edit metadata |
| 2 | 4 | Delete books |
| 3 | 8 | Change password |
| ... | ... | ... |

Combine permissions using addition: `1 + 2 + 4 = 7` (Upload + Edit + Delete)

### WHMCS Role Examples

**Example 1: Admin Role**
```json
{
  "admin": 15,     // All permissions
  "staff": 7       // Upload + Edit + Delete
}
```

**Example 2: Read-Only Staff**
```json
{
  "admin": 15,
  "staff": 2,      // Edit metadata only
  "client": 0      // Read-only
}
```

**Example 3: Multiple Admin Roles**
```json
{
  "administrator": 15,
  "super_admin": 15,
  "manager": 15,
  "staff": 7,
  "client": 0
}
```

### Testing Role Mapping

```bash
# Test as admin
curl -X POST https://your-calibre-domain.com/oidc/login \
  -H "Content-Type: application/json" \
  -d '{"role": "admin"}'

# Test as client
curl -X POST https://your-calibre-domain.com/oidc/login \
  -H "Content-Type: application/json" \
  -d '{"role": "client"}'
```

---

## Part 5: Product-Based Access Control

Product-based access control allows you to grant Calibre-Web permissions based on WHMCS products/subscriptions rather than just roles. This enables tiered access models where different products grant different permission levels.

### Overview

**Use Cases:**
- **Subscription Tiers**: Premium, Standard, Basic memberships with different access levels
- **Time-Limited Access**: Automatic permission revocation when subscriptions expire
- **Product Bundles**: Different product combinations grant different permissions
- **Trial Periods**: Limited access for trial products

**How It Works:**
```
WHMCS User Login
       ↓
User has products: ["Premium eBook Access", "Editor Add-on"]
       ↓
Product Mapping:
  - "Premium eBook Access" → Download | Upload | Viewer
  - "Editor Add-on" → Edit
       ↓
Final Permissions: Download | Upload | Viewer | Edit
```

### Step 1: Install WHMCS Hook for Product Information

WHMCS needs to include product information in the OAuth2 userinfo response. We'll install a custom hook that automatically adds this data.

**1.1: Locate the Hook File**

The WHMCS hook file is included with Calibre-Web:

```
docs/whmcs/oauth_products.php
```

**1.2: Install the Hook on Your WHMCS Server**

Copy the hook file to your WHMCS installation:

```bash
# Method 1: Direct copy (if on same server)
cp /path/to/calibre-web/docs/whmcs/oauth_products.php \
   /path/to/whmcs/includes/hooks/oauth_products.php

# Method 2: Using SCP (if on different server)
scp docs/whmcs/oauth_products.php \
    user@whmcs-server:/path/to/whmcs/includes/hooks/
```

**Via FTP/SFTP:**
1. Download `oauth_products.php` from Calibre-Web docs/whmcs directory
2. Upload to WHMCS server at: `/includes/hooks/oauth_products.php`

**1.3: Set Proper Permissions**

```bash
# On your WHMCS server
chmod 644 /path/to/whmcs/includes/hooks/oauth_products.php
chown www-data:www-data /path/to/whmcs/includes/hooks/oauth_products.php
```

Replace `www-data:www-data` with your web server's user/group (may be `apache:apache` or `nginx:nginx`).

**1.4: Verify Hook Installation**

The hook activates automatically. To verify:

1. Log in to **WHMCS Admin Panel**
2. Navigate to **Utilities → Logs → Module Log**
3. Look for "OAuth Products Hook" entries (if any errors occur)

Alternatively, test the userinfo endpoint directly (see Step 1.6 below).

**1.5: Hook Functionality**

The hook does the following:

- **Intercepts** OAuth2 userinfo requests
- **Queries** WHMCS database for user's products/services
- **Filters** by product status (Active, Suspended by default)
- **Adds** product information to the userinfo response

**What Information is Included:**

For each product/service:
- `id`: Product ID (string)
- `name`: Product name from WHMCS
- `status`: Current status (Active, Suspended, etc.)
- `expiry_date`: Next due date (for expiry checking)

**1.6: Test the Hook**

After installation, verify the hook is working:

```bash
# Step 1: Get an access token via OAuth flow
# (Log in via Calibre-Web OIDC to get a token)

# Step 2: Test the userinfo endpoint
curl -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
     https://whmcs.example.com/oauth/userinfo
```

**Expected UserInfo Format:**

```json
{
  "sub": "whmcs_user_123",
  "email": "user@example.com",
  "name": "John Doe",
  "roles": ["client"],
  "products": [
    {
      "id": "15",
      "name": "Premium eBook Access",
      "status": "Active",
      "expiry_date": "2025-12-31"
    },
    {
      "id": "23",
      "name": "Editor Add-on",
      "status": "Active",
      "expiry_date": "2025-12-31"
    }
  ]
}
```

### Step 2: Enable Product Mapping in Calibre-Web

1. Navigate to **Admin → Authentication → OIDC Configuration**

2. Scroll to **Product-Based Access Control** section

3. Configure the following settings:

   ```
   Enable Product Mapping: ☑ Enabled
   Products Claim Name: products
   Product Permission Mode: replace
   Fallback to Role Mapping: ☑ Enabled
   ```

**Product Permission Modes:**

- **replace**: Products override roles completely (use product permissions only)
- **combine**: Products + Roles combined with OR (additive permissions)
- **products_only**: Only use products, ignore roles entirely

4. Click **Save Changes**

### Step 3: Configure Product Mappings

Product mappings define which WHMCS products grant which Calibre-Web permissions.

1. Navigate to **Admin → Authentication → Product Mappings**

2. Click **Add Product Mapping**

3. Fill in the product mapping form:

**Example: Premium Subscription**

```
Provider Name: whmcs
Product ID: 15
Product Name: Premium eBook Access
Product Description: Full access to download, upload, and edit books
Calibre Permissions:
  ☑ Admin
  ☑ Download
  ☑ Upload
  ☑ Edit
  ☑ View
  ☑ Delete
Priority: 100
Require Active Status: ☑ Yes
Check Expiry Date: ☑ Yes
```

**Example: Standard Subscription**

```
Provider Name: whmcs
Product ID: 12
Product Name: Standard eBook Access
Calibre Permissions:
  ☐ Admin
  ☑ Download
  ☑ Upload
  ☐ Edit
  ☑ View
  ☐ Delete
Priority: 50
Require Active Status: ☑ Yes
Check Expiry Date: ☑ Yes
```

**Example: Trial Access**

```
Provider Name: whmcs
Product ID: 8
Product Name: Trial Access
Calibre Permissions:
  ☐ Admin
  ☑ Download
  ☐ Upload
  ☐ Edit
  ☑ View
  ☐ Delete
Priority: 10
Require Active Status: ☑ Yes
Check Expiry Date: ☑ Yes
```

4. Click **Save Mapping**

5. Repeat for all products you want to map

### Step 4: Understanding Priority

When a user has multiple products, priority determines which permissions take precedence.

**Priority Rules:**
- Higher priority = takes precedence
- Permissions are combined with OR operation
- Example:
  - User has: "Premium Access" (priority 100) + "Trial Access" (priority 10)
  - Result: Premium permissions (higher priority wins)
  - If combine mode: Premium OR Trial permissions (union of both)

**Best Practices:**
- Premium products: 100+
- Standard products: 50-99
- Basic products: 20-49
- Trial products: 1-19

### Step 5: Testing Product-Based Access

**Test 1: User with Single Product**

1. Create a test WHMCS user with "Premium eBook Access" product
2. Log in to Calibre-Web via OIDC
3. Verify user has premium permissions (download, upload, edit, view, delete)

**Test 2: User with Multiple Products**

1. Create a test user with both "Premium Access" and "Editor Add-on"
2. Log in to Calibre-Web
3. Verify permissions are combined correctly

**Test 3: Expired Product**

1. Set a product's expiry date to the past in WHMCS
2. User logs in to Calibre-Web
3. Verify that expired product permissions are NOT granted

**Test 4: Suspended Product**

1. Suspend a product in WHMCS
2. User logs in to Calibre-Web
3. Verify permissions are revoked (if "Require Active Status" is enabled)

### Step 6: Webhook Integration (Optional)

For real-time permission updates when products change in WHMCS, configure webhooks.

**Create WHMCS Webhook:**

1. In WHMCS Admin: **Setup → Automation Settings → Webhook Notifications**

2. Create webhook for product events:
   ```
   Webhook URL: https://your-calibre-domain.com/oidc/webhook
   Events:
     - ServiceStatusChange
     - ServiceDelete
     - ServiceEdit
   ```

3. Configure webhook authentication (recommended):
   ```
   Method: HMAC SHA256
   Secret: [generate-secure-secret]
   ```

**Configure Calibre-Web Webhook Handler:**

1. Navigate to **Admin → OIDC Configuration**

2. Scroll to **Webhook Settings**:
   ```
   Enable Webhooks: ☑ Yes
   Webhook Secret: [same-as-whmcs-secret]
   ```

3. Save configuration

**Webhook Flow:**
```
WHMCS Product Change
        ↓
WHMCS sends webhook to Calibre-Web
        ↓
Calibre-Web validates webhook signature
        ↓
User permissions recalculated
        ↓
User's next request uses updated permissions
```

### Permission Calculation Examples

**Example 1: Replace Mode (Default)**

```
User has:
  - WHMCS Role: "client" → Download | View
  - Active Product: "Premium Access" → Download | Upload | Edit | View

Mode: replace
Result: Download | Upload | Edit | View (product overrides role)
```

**Example 2: Combine Mode**

```
User has:
  - WHMCS Role: "client" → Download | View
  - Active Product: "Editor Add-on" → Edit

Mode: combine
Result: Download | View | Edit (role + product combined)
```

**Example 3: Products Only Mode**

```
User has:
  - WHMCS Role: "admin" → Full access
  - Active Product: "Basic Access" → Download | View

Mode: products_only
Result: Download | View (role ignored completely)
```

**Example 4: Fallback to Roles**

```
User has:
  - WHMCS Role: "client" → Download | View
  - No active products

Fallback to Role Mapping: Enabled
Result: Download | View (falls back to role mapping)
```

**Example 5: No Products, No Fallback**

```
User has:
  - WHMCS Role: "client" → Download | View
  - No active products

Fallback to Role Mapping: Disabled
Result: No permissions (access denied)
```

### Database Schema

Product mappings are stored in the `oidc_product_mapping` table:

```sql
CREATE TABLE oidc_product_mapping (
    id INTEGER PRIMARY KEY,
    provider_name VARCHAR(64) NOT NULL,
    product_id VARCHAR(64) NOT NULL,
    product_name VARCHAR(256),
    product_description TEXT,
    calibre_role INTEGER NOT NULL,
    priority INTEGER DEFAULT 0,
    require_active BOOLEAN DEFAULT TRUE,
    check_expiry BOOLEAN DEFAULT TRUE,
    created_at DATETIME NOT NULL,
    updated_at DATETIME,
    UNIQUE(provider_name, product_id)
);
```

User product information is cached in `oidc_user_mapping`:

```sql
ALTER TABLE oidc_user_mapping ADD COLUMN active_products TEXT;
ALTER TABLE oidc_user_mapping ADD COLUMN product_permissions INTEGER;
ALTER TABLE oidc_user_mapping ADD COLUMN last_product_sync DATETIME;
```

### Troubleshooting Product Access

**Issue 1: Products not appearing in userinfo**

**Cause**: WHMCS not configured to include products

**Solution**:
- Verify WHMCS hook is installed and activated
- Check WHMCS logs for OAuth2 errors
- Test userinfo endpoint directly:
  ```bash
  curl -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
       https://whmcs.example.com/oauth/userinfo
  ```

**Issue 2: User has no permissions despite active products**

**Cause**: Product mappings not configured

**Solution**:
1. Go to Admin → Product Mappings
2. Verify product IDs match WHMCS product IDs exactly
3. Check that products are mapped with appropriate permissions

**Issue 3: Expired products still granting access**

**Cause**: "Check Expiry Date" disabled in product mapping

**Solution**:
1. Edit product mapping
2. Enable "Check Expiry Date"
3. User must re-login to refresh permissions

**Issue 4: Webhooks not updating permissions**

**Cause**: Webhook configuration mismatch

**Solution**:
1. Verify webhook URL is correct and accessible
2. Check webhook secret matches in both WHMCS and Calibre-Web
3. Review Calibre-Web logs for webhook errors:
   ```bash
   grep "webhook" /var/log/calibre-web.log
   ```

### Advanced: Custom Permission Logic

For advanced use cases, you can customize permission calculation in:

`cps/oidc/product_mapper.py:calculate_final_permissions()`

This function determines how product permissions, role permissions, and configuration settings combine to produce the final permission set.

---

## Part 6: Troubleshooting

### Issue 1: "OIDC authentication is not enabled"

**Cause**: OIDC is not enabled in configuration

**Solution**:
1. Go to Admin → OIDC Configuration
2. Check "Enabled" checkbox
3. Save configuration

### Issue 2: "Failed to discover OIDC configuration"

**Cause**: Cannot reach WHMCS `.well-known/openid-configuration`

**Solution**:
1. Verify WHMCS URL is correct (no trailing slash)
2. Check WHMCS OAuth2 server is enabled
3. Test manually:
   ```bash
   curl https://your-whmcs-domain.com/.well-known/openid-configuration
   ```
4. Check firewall/network connectivity
5. Verify SSL certificate is valid

### Issue 3: "Invalid client credentials"

**Cause**: Client ID or Secret incorrect

**Solution**:
1. Verify credentials in WHMCS Admin → API Credentials
2. Re-enter Client Secret in Calibre-Web (it's encrypted)
3. Ensure no extra spaces in credentials
4. Regenerate credentials in WHMCS if needed

### Issue 4: "Redirect URI mismatch"

**Cause**: Redirect URI doesn't match between WHMCS and Calibre-Web

**Solution**:
1. Check WHMCS OAuth2 client redirect URIs
2. Ensure exact match: `https://your-calibre-domain.com/oidc/callback`
3. No trailing slash
4. Protocol must match (http vs https)
5. Update both if domain changed

### Issue 5: User created but no permissions

**Cause**: Role mapping not configured or WHMCS roles not sent

**Solution**:
1. Verify "roles" scope is included
2. Check WHMCS sends roles claim in userinfo
3. Configure role mapping in Calibre-Web
4. Set appropriate default_role
5. Check OIDC Audit Log for received claims

### Issue 6: "Token expired" errors

**Cause**: Access token expired, refresh failed

**Solution**:
1. Verify refresh token is being stored
2. Check token expiration time in WHMCS
3. Ensure "refresh_token" grant type is enabled
4. Check OIDC Tokens table in database

### Issue 7: Users can't login after OIDC setup

**Cause**: Local authentication disabled or users need to link accounts

**Solution**:
1. Keep local authentication enabled during migration
2. Users with existing accounts need to:
   - Login with local password first
   - Then use "Link OIDC Account" feature
3. Or delete old account and let OIDC recreate it

### Debugging Tips

**Enable Debug Logging:**
```python
# In config_sql.py or environment
import logging
logging.basicConfig(level=logging.DEBUG)
```

**Check OIDC Audit Log:**
```sql
SELECT * FROM oidc_audit_log ORDER BY created_at DESC LIMIT 10;
```

**Verify Database Migration:**
```sql
-- Check OIDC columns exist
PRAGMA table_info(user);

-- Check OIDC tables exist
SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'oidc%';
```

**Test OIDC Endpoints Manually:**
```bash
# Get authorization URL
curl -X GET "https://your-whmcs-domain.com/oauth/authorize?client_id=XXX&response_type=code&redirect_uri=https://your-calibre-domain.com/oidc/callback&scope=openid+profile+email"

# Exchange code for token
curl -X POST "https://your-whmcs-domain.com/oauth/token" \
  -d "grant_type=authorization_code" \
  -d "code=AUTH_CODE" \
  -d "client_id=XXX" \
  -d "client_secret=YYY" \
  -d "redirect_uri=https://your-calibre-domain.com/oidc/callback"

# Get userinfo
curl -X GET "https://your-whmcs-domain.com/oauth/userinfo" \
  -H "Authorization: Bearer ACCESS_TOKEN"
```

---

## Security Considerations

### Production Checklist

- [ ] **HTTPS Enforced**: Both WHMCS and Calibre-Web use HTTPS
- [ ] **Valid SSL Certificates**: No self-signed certificates in production
- [ ] **Strong Client Secret**: Generated by WHMCS, kept secure
- [ ] **Secrets Encrypted**: Client secret encrypted in Calibre-Web database
- [ ] **Token Encryption**: Access/refresh tokens encrypted at rest
- [ ] **PKCE Enabled**: Code challenge used in authorization flow
- [ ] **State Validation**: CSRF protection enabled
- [ ] **Nonce Validation**: Replay attack protection enabled
- [ ] **Token Expiration**: Short-lived access tokens (< 1 hour recommended)
- [ ] **Refresh Token Rotation**: New refresh token issued on refresh
- [ ] **Audit Logging**: All OIDC events logged
- [ ] **Rate Limiting**: Login attempts limited

### Secrets Management

**Client Secret Storage:**
- Encrypted using Fernet (AES-128-CBC)
- Encryption key derived from `config_calibre_uuid`
- Never logged or displayed after initial setup

**Token Storage:**
- Access tokens encrypted in `oidc_tokens` table
- Refresh tokens encrypted separately
- Tokens automatically cleaned up on expiration

### Network Security

**Firewall Rules:**
```bash
# Allow HTTPS from Calibre-Web to WHMCS
iptables -A OUTPUT -p tcp -d whmcs-ip --dport 443 -j ACCEPT

# Allow user browsers to both
iptables -A INPUT -p tcp --dport 443 -j ACCEPT
```

**Reverse Proxy Configuration (Nginx):**
```nginx
server {
    listen 443 ssl http2;
    server_name your-calibre-domain.com;

    ssl_certificate /path/to/cert.pem;
    ssl_certificate_key /path/to/key.pem;
    ssl_protocols TLSv1.2 TLSv1.3;

    location /oidc/ {
        proxy_pass http://localhost:8083;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto https;
    }
}
```

### User Privacy

**Data Collected from WHMCS:**
- User ID (sub claim)
- Email address
- Username
- Display name
- Roles

**Data Stored in Calibre-Web:**
- User attributes (email, name, username)
- OIDC subject identifier
- Last login timestamp
- Encrypted access/refresh tokens
- Audit log (IP, user agent, timestamps)

**GDPR Compliance:**
- Users can unlink OIDC accounts
- Audit logs can be purged
- Personal data encrypted at rest
- Data minimization (only necessary claims collected)

---

## Advanced Configuration

### Custom Claim Mapping

If WHMCS uses different claim names:

```json
{
  "username_claim": "username",
  "email_claim": "email_address",
  "name_claim": "display_name",
  "roles_claim": "groups"
}
```

### Multiple OIDC Providers

Currently, Calibre-Web supports one OIDC provider at a time. To support multiple providers, you would need to:

1. Modify `OIDCConfig` model to support multiple providers
2. Update UI to select provider during login
3. Implement provider-specific logic

### Webhook Integration (Future)

WHMCS can send webhooks for events:
- User suspended
- User deleted
- Role changed

Configure webhook URL: `https://your-calibre-domain.com/oidc/webhook`

Add webhook secret for security.

### Account Linking

**Manual Linking:**
1. User logs in with local password
2. Navigates to Profile → Link OIDC Account
3. Completes OIDC authentication
4. Accounts are linked

**Automatic Linking:**
If `auto_provision_users` is enabled and user with matching email exists, account is automatically linked on first OIDC login.

### Session Management

**Session Timeout:**
- Calibre-Web session timeout: Configured in General Settings
- OIDC token lifetime: Configured in WHMCS
- Users must re-authenticate when token expires

**Logout:**
- Clicking "Logout" clears Calibre-Web session
- Optionally redirects to WHMCS logout endpoint
- WHMCS session is also terminated

---

## Maintenance

### Regular Tasks

**Weekly:**
- Review OIDC audit logs for suspicious activity
- Check for failed login attempts
- Verify user provisioning is working

**Monthly:**
- Update Authlib library: `pip install -U authlib`
- Review and prune old audit logs
- Check token expiration settings

**Quarterly:**
- Rotate client secret in WHMCS
- Update client secret in Calibre-Web
- Review role mappings
- Audit user permissions

### Backup

**Database Backup:**
```bash
# Backup including OIDC tables
sqlite3 app.db ".backup app-backup-$(date +%Y%m%d).db"
```

**Configuration Backup:**
```bash
# Backup OIDC configuration
sqlite3 app.db "SELECT * FROM oidc_config;" > oidc-config-backup.sql
```

### Monitoring

**Health Check Endpoint:**
```bash
# Check OIDC is configured and reachable
curl https://your-calibre-domain.com/admin/oidc/status
```

**Metrics to Monitor:**
- OIDC login success rate
- Token refresh success rate
- User provisioning errors
- Discovery endpoint availability
- Average login time

---

## Support

### Documentation

- **Calibre-Web OIDC**: `docs/OIDC_INSTALLATION.md` (this file)
- **Test Suite**: `tests/README_OIDC_TESTS.md`
- **WHMCS OAuth2**: [WHMCS OAuth2 Documentation](https://docs.whmcs.com)

### Logs

**Calibre-Web Logs:**
```bash
tail -f /var/log/calibre-web/calibre-web.log | grep -i oidc
```

**OIDC Audit Logs:**
```sql
SELECT * FROM oidc_audit_log
WHERE success = 0
ORDER BY created_at DESC
LIMIT 20;
```

### Common Questions

**Q: Can users still use local passwords?**
A: Yes, local authentication remains available. OIDC is an additional option.

**Q: What happens if WHMCS is down?**
A: Local authentication still works. OIDC users can't login until WHMCS is back.

**Q: Can I disable OIDC after enabling it?**
A: Yes, uncheck "Enabled" in OIDC configuration. Existing users keep their accounts.

**Q: How do I migrate all users to OIDC?**
A: Users must login via OIDC once to link their accounts. Or delete local accounts and let OIDC recreate them.

**Q: Does this work with WHMCS Cloud?**
A: Yes, WHMCS Cloud supports OAuth2. Follow the same steps.

---

## Appendix

### OIDC Flow Diagram

```
User                Browser              Calibre-Web           WHMCS
 |                     |                      |                  |
 |--1. Click "Login with WHMCS"-------------->|                  |
 |                     |                      |                  |
 |                     |<--2. Redirect to-----|                  |
 |                     |   Authorization URL  |                  |
 |                     |                      |                  |
 |                     |--3. GET /oauth/authorize-------------->|
 |                     |                      |                  |
 |<-4. Login Page-----------------------------------[WHMCS Login]|
 |--5. Enter Credentials-------------------------------->|        |
 |                     |                      |                  |
 |                     |<--6. Redirect with code---------------- |
 |                     |                      |                  |
 |                     |--7. POST to /oidc/callback------------>|
 |                     |                      |                  |
 |                     |                      |--8. Exchange code->|
 |                     |                      |   for tokens      |
 |                     |                      |<--9. Tokens-------|
 |                     |                      |                  |
 |                     |                      |--10. Get userinfo->|
 |                     |                      |<--11. User claims-|
 |                     |                      |                  |
 |                     |                      |--12. Provision   |
 |                     |                      |    user in DB    |
 |                     |                      |                  |
 |                     |<--13. Set session----|                  |
 |                     |    Redirect to home  |                  |
 |<-14. Logged In------|                      |                  |
```

### Database Schema

**OIDC Tables:**
```sql
-- Configuration
CREATE TABLE oidc_config (
    id INTEGER PRIMARY KEY,
    provider_name VARCHAR(64) UNIQUE,
    enabled BOOLEAN,
    issuer_url VARCHAR(512),
    client_id VARCHAR(256),
    client_secret_encrypted VARCHAR(512),
    -- ... more fields
);

-- User Mapping
CREATE TABLE oidc_user_mapping (
    id INTEGER PRIMARY KEY,
    user_id INTEGER REFERENCES user(id),
    subject VARCHAR(256),
    email VARCHAR(256),
    -- ... more fields
);

-- Tokens
CREATE TABLE oidc_tokens (
    id INTEGER PRIMARY KEY,
    user_id INTEGER REFERENCES user(id),
    access_token_encrypted TEXT,
    refresh_token_encrypted TEXT,
    expires_at DATETIME,
    -- ... more fields
);

-- Sessions
CREATE TABLE oidc_sessions (
    id INTEGER PRIMARY KEY,
    state VARCHAR(64) UNIQUE,
    code_verifier VARCHAR(128),
    code_challenge VARCHAR(64),
    expires_at DATETIME,
    -- ... more fields
);

-- Audit Log
CREATE TABLE oidc_audit_log (
    id INTEGER PRIMARY KEY,
    user_id INTEGER,
    event_type VARCHAR(64),
    success BOOLEAN,
    error_message TEXT,
    ip_address VARCHAR(45),
    created_at DATETIME
);
```

### Sample WHMCS UserInfo Response

```json
{
  "sub": "12345",
  "email": "john.doe@example.com",
  "email_verified": true,
  "preferred_username": "johndoe",
  "name": "John Doe",
  "given_name": "John",
  "family_name": "Doe",
  "roles": ["client"],
  "id": "12345",
  "updated_at": 1640000000
}
```

---

## Version History

- **v1.0.0** - Initial OIDC/WHMCS integration
- **v1.1.0** - Added role mapping
- **v1.2.0** - Added webhook support
- **v1.3.0** - Added audit logging

---

## License

This documentation is part of Calibre-Web and is licensed under GPLv3.

---

**Last Updated**: 2025-11-21
**Maintainer**: Calibre-Web Development Team
