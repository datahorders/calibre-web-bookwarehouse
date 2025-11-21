# WHMCS OAuth Products Hook

This directory contains the WHMCS hook file needed for product-based access control integration with Calibre-Web.

## Overview

The `oauth_products.php` hook extends WHMCS OAuth2 userinfo endpoint to include product/subscription information. This allows Calibre-Web to grant permissions based on which WHMCS products a user owns.

## Quick Start

### 1. Copy Hook to WHMCS

```bash
# On WHMCS server
cp oauth_products.php /path/to/whmcs/includes/hooks/oauth_products.php
```

### 2. Set Permissions

```bash
chmod 644 /path/to/whmcs/includes/hooks/oauth_products.php
chown www-data:www-data /path/to/whmcs/includes/hooks/oauth_products.php
```

### 3. Test Installation

```bash
# Get access token via OAuth flow first, then:
curl -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
     https://whmcs.example.com/oauth/userinfo
```

You should see a `products` array in the response.

## What It Does

The hook automatically:

1. **Intercepts** OAuth2 userinfo requests
2. **Queries** WHMCS database for user's products
3. **Filters** products by status (Active, Suspended by default)
4. **Adds** product array to userinfo response

### Example Output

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
      "id": "8",
      "name": "Trial Access",
      "status": "Active",
      "expiry_date": "2025-02-28"
    }
  ]
}
```

## Configuration

Open `oauth_products.php` and modify the CONFIGURATION section:

### Product Statuses

```php
// Default: Include Active and Suspended products
$includedStatuses = ['Active', 'Suspended'];

// Option: Only include active products
$includedStatuses = ['Active'];

// Option: Include all products (not recommended)
$includedStatuses = ['Active', 'Pending', 'Suspended', 'Terminated', 'Cancelled'];
```

**Recommendation**: Include 'Suspended' so Calibre-Web can handle suspended products separately from terminated products.

### Expiry Date

```php
// Include expiry dates (recommended)
$includeExpiryDate = true;

// Date format (ISO 8601 recommended)
$dateFormat = 'Y-m-d';  // 2025-12-31

// Other formats:
$dateFormat = 'd/m/Y';  // 31/12/2025
$dateFormat = 'c';      // 2025-12-31T00:00:00+00:00
```

### Description Field

```php
// Include product descriptions (optional, increases payload)
$includeDescription = false;  // Default

// Enable if you need descriptions in Calibre-Web
$includeDescription = true;
```

### Logging

```php
// Enable error logging to WHMCS Module Log
$enableLogging = true;

// Disable logging (for production)
$enableLogging = false;
```

## How Calibre-Web Uses This Data

### Product Mapping Example

In Calibre-Web, you configure product mappings:

| Product ID | Product Name | Permissions | Priority |
|------------|--------------|-------------|----------|
| 15 | Premium eBook Access | Download, Upload, Edit, View | 100 |
| 12 | Standard eBook Access | Download, Upload, View | 50 |
| 8 | Trial Access | Download, View | 10 |

When a user logs in via OIDC:

1. WHMCS returns products array (via this hook)
2. Calibre-Web looks up each product ID in mappings
3. Calculates final permissions based on mode:
   - **Replace**: Products override role permissions
   - **Combine**: Products + Role permissions (union)
   - **Products Only**: Only use products, ignore roles

### Example Permission Calculation

```
User has products:
  - Premium eBook Access (ID: 15)
  - Trial Access (ID: 8)

Calibre-Web calculates:
  - Product 15: Download | Upload | Edit | View (priority 100)
  - Product 8: Download | View (priority 10)

Mode: Replace (default)
Result: Download | Upload | Edit | View (highest priority wins)

Mode: Combine
Result: Download | Upload | Edit | View (union of all)
```

## Verification

### Check Hook is Active

1. Log in to **WHMCS Admin Panel**
2. Navigate to **Utilities → Logs → Module Log**
3. Look for "OAuth Products Hook" entries
4. If no errors appear, the hook is working

### Test Userinfo Endpoint

```bash
# Step 1: Log in to Calibre-Web via OIDC to get token
# Step 2: Use developer tools to capture access_token
# Step 3: Test WHMCS endpoint

curl -s -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
     https://whmcs.example.com/oauth/userinfo | jq .

# Expected output should include:
# {
#   "sub": "...",
#   "email": "...",
#   "products": [...]  <-- This key should exist
# }
```

### Check Database Directly

```sql
-- Check user's products
SELECT
    c.id as client_id,
    c.email,
    p.id as product_id,
    p.name as product_name,
    h.domainstatus as status,
    h.nextduedate as expiry
FROM tblclients c
JOIN tblhosting h ON h.userid = c.id
JOIN tblproducts p ON p.id = h.packageid
WHERE c.id = 123;  -- Replace with actual user ID
```

## Troubleshooting

### Products Not Appearing in Userinfo

**Check 1: Hook File Location**
```bash
ls -la /path/to/whmcs/includes/hooks/oauth_products.php
# Should show: -rw-r--r-- 1 www-data www-data
```

**Check 2: PHP Syntax**
```bash
php -l /path/to/whmcs/includes/hooks/oauth_products.php
# Should show: No syntax errors detected
```

**Check 3: User Has Products**
```sql
SELECT * FROM tblhosting WHERE userid = 123;
```

**Check 4: Product Status**
```sql
SELECT domainstatus, COUNT(*)
FROM tblhosting
WHERE userid = 123
GROUP BY domainstatus;
```

Make sure status matches `$includedStatuses` in hook configuration.

**Check 5: Enable Logging**
```php
// In oauth_products.php
$enableLogging = true;
```

Then check: **Utilities → Logs → Module Log**

### Empty Products Array

**Cause**: User has no active products matching filter

**Solution**:
1. Check product status in WHMCS
2. Verify `$includedStatuses` includes the status
3. Ensure products are properly linked in `tblhosting`

### Hook Not Loading

**Cause**: File permissions or PHP errors

**Solution**:
```bash
# Fix permissions
chmod 644 oauth_products.php
chown www-data:www-data oauth_products.php

# Check PHP error log
tail -f /var/log/php-errors.log

# Test PHP syntax
php -l oauth_products.php
```

### Wrong Product IDs

**Cause**: Product ID type mismatch (integer vs string)

**Solution**: Hook converts IDs to strings automatically:
```php
'id' => (string)$product->product_id,
```

Ensure Calibre-Web product mappings use string IDs: `"15"` not `15`

## Security Considerations

### Access Control

- Hook only executes during OAuth2 userinfo requests
- WHMCS validates OAuth2 access token before calling hook
- No additional authentication needed in hook

### Data Exposure

The hook exposes:
- ✅ Product IDs (needed for mapping)
- ✅ Product names (public information)
- ✅ Product status (Active, Suspended, etc.)
- ✅ Expiry dates (needed for access control)
- ❌ Payment information (NOT included)
- ❌ Pricing (NOT included)
- ❌ Billing details (NOT included)

### Performance

- **Database Query**: 1 query per userinfo request (with JOIN)
- **Cache**: Not needed (userinfo requests are infrequent)
- **Impact**: Minimal (<10ms additional latency)

### Logging

When `$enableLogging = true`:
- Logs to WHMCS Module Log
- Includes product IDs and names
- Does NOT log sensitive data
- Disable in production to reduce log volume

## Advanced Configuration

### Custom Product Selection

Modify the query to include specific product types:

```php
$products = Capsule::table('tblhosting')
    ->join('tblproducts', 'tblhosting.packageid', '=', 'tblproducts.id')
    ->join('tblproductgroups', 'tblproducts.gid', '=', 'tblproductgroups.id')
    ->where('tblhosting.userid', $userId)
    ->where('tblproductgroups.name', 'eBook Access')  // Only specific group
    ->whereIn('tblhosting.domainstatus', ['Active'])
    ->select([...])
    ->get();
```

### Include Addon Products

```php
// Add addon products to the response
$addons = Capsule::table('tblhostingaddons')
    ->join('tbladdons', 'tblhostingaddons.addonid', '=', 'tbladdons.id')
    ->join('tblhosting', 'tblhostingaddons.hostingid', '=', 'tblhosting.id')
    ->where('tblhosting.userid', $userId)
    ->where('tblhostingaddons.status', 'Active')
    ->select([
        'tbladdons.id as product_id',
        'tbladdons.name as product_name',
        'tblhostingaddons.status as status',
    ])
    ->get();

// Merge addons with products
foreach ($addons as $addon) {
    $productList[] = [
        'id' => 'addon_' . $addon->product_id,
        'name' => $addon->product_name,
        'status' => $addon->status,
        'type' => 'addon'
    ];
}
```

### Custom Fields

Include custom product fields:

```php
->join('tblcustomfields', 'tblcustomfields.relid', '=', 'tblproducts.id')
->join('tblcustomfieldsvalues', function($join) use ($userId) {
    $join->on('tblcustomfieldsvalues.fieldid', '=', 'tblcustomfields.id')
         ->where('tblcustomfieldsvalues.relid', '=', $userId);
})
->addSelect('tblcustomfieldsvalues.value as custom_field')
```

## Support

For issues with:

- **Hook Installation**: Check WHMCS documentation on hooks
- **Product-Based Access**: See Calibre-Web OIDC Installation Guide
- **Permission Mapping**: See `docs/OIDC_INSTALLATION.md` Part 5

## Version History

- **1.0.0** (2025-01-21)
  - Initial release
  - Support for products/services from tblhosting
  - Configurable status filtering
  - Optional expiry date and description fields
  - Error logging to WHMCS Module Log

## License

MIT License - See Calibre-Web license for details
