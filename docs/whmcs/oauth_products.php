<?php
/**
 * WHMCS OAuth2 Products Hook for Calibre-Web Integration
 *
 * This hook extends the WHMCS OAuth2 userinfo endpoint to include
 * product/subscription information for use with Calibre-Web's
 * product-based access control system.
 *
 * @package    WHMCS
 * @subpackage Hooks
 * @copyright  2025
 * @license    MIT
 * @version    1.0.0
 *
 * Installation:
 *   1. Copy this file to: /includes/hooks/oauth_products.php
 *   2. Set permissions: chmod 644 oauth_products.php
 *   3. The hook will activate automatically
 *
 * Requirements:
 *   - WHMCS 8.0 or higher
 *   - OAuth2 Server enabled in WHMCS
 *   - Calibre-Web with OIDC support
 *
 * Configuration:
 *   See CONFIGURATION section below to customize behavior
 */

use WHMCS\Database\Capsule;

/**
 * Hook: OAuth2UserInfoReturned
 *
 * This hook is triggered when WHMCS returns userinfo data via the
 * OAuth2 /userinfo endpoint. We intercept this to add product data.
 *
 * @param array $vars Original userinfo data from WHMCS
 * @return array Modified userinfo data with products included
 */
add_hook('OAuth2UserInfoReturned', 1, function($vars) {

    // =========================================================================
    // CONFIGURATION - Modify these settings as needed
    // =========================================================================

    /**
     * Product statuses to include
     *
     * Options: 'Active', 'Pending', 'Suspended', 'Terminated', 'Cancelled'
     * Default: ['Active', 'Suspended']
     *
     * Note: Including 'Suspended' allows Calibre-Web to handle suspension
     *       logic separately from complete removal
     */
    $includedStatuses = ['Active', 'Suspended'];

    /**
     * Include expiry dates
     *
     * If true, includes 'expiry_date' field for each product
     * Calibre-Web can use this for automatic access revocation
     */
    $includeExpiryDate = true;

    /**
     * Include product descriptions
     *
     * If true, includes product description in the response
     * Useful for debugging but increases payload size
     */
    $includeDescription = false;

    /**
     * Date format for expiry dates
     *
     * PHP date() format string
     * Default: 'Y-m-d' (ISO 8601 date format)
     */
    $dateFormat = 'Y-m-d';

    /**
     * Log errors to WHMCS module log
     *
     * If true, logs any errors that occur during product fetching
     * Useful for debugging
     */
    $enableLogging = true;

    // =========================================================================
    // END CONFIGURATION
    // =========================================================================

    try {
        // Extract user ID from the original vars
        $userId = $vars['user_id'] ?? null;

        // Validate user ID exists
        if (!$userId) {
            if ($enableLogging) {
                logModuleCall(
                    'OAuth Products Hook',
                    'Error',
                    'No user_id in OAuth2 userinfo',
                    'User ID not found in vars array',
                    null,
                    []
                );
            }
            return $vars; // Return original data unchanged
        }

        // Query database for user's products/services
        $query = Capsule::table('tblhosting')
            ->join('tblproducts', 'tblhosting.packageid', '=', 'tblproducts.id')
            ->where('tblhosting.userid', $userId)
            ->whereIn('tblhosting.domainstatus', $includedStatuses);

        // Select fields based on configuration
        $selectFields = [
            'tblproducts.id as product_id',
            'tblproducts.name as product_name',
            'tblhosting.domainstatus as status',
        ];

        if ($includeExpiryDate) {
            $selectFields[] = 'tblhosting.nextduedate as expiry_date';
        }

        if ($includeDescription) {
            $selectFields[] = 'tblproducts.description as product_description';
        }

        $products = $query->select($selectFields)->get();

        // Build product list array
        $productList = [];
        foreach ($products as $product) {
            $productData = [
                'id' => (string)$product->product_id,
                'name' => $product->product_name,
                'status' => $product->status,
            ];

            // Add optional fields if enabled
            if ($includeExpiryDate && !empty($product->expiry_date)) {
                // Format date if it's a valid date
                try {
                    $date = new DateTime($product->expiry_date);
                    $productData['expiry_date'] = $date->format($dateFormat);
                } catch (Exception $e) {
                    $productData['expiry_date'] = $product->expiry_date;
                }
            }

            if ($includeDescription && !empty($product->product_description)) {
                $productData['description'] = strip_tags($product->product_description);
            }

            $productList[] = $productData;
        }

        // Log success if logging enabled (only in debug scenarios)
        if ($enableLogging && count($productList) > 0) {
            logModuleCall(
                'OAuth Products Hook',
                'Success',
                "User ID: {$userId}",
                "Found " . count($productList) . " product(s)",
                json_encode($productList, JSON_PRETTY_PRINT),
                []
            );
        }

        // Add products to userinfo response
        $vars['products'] = $productList;

    } catch (Exception $e) {
        // Log any errors that occur
        if ($enableLogging) {
            logModuleCall(
                'OAuth Products Hook',
                'Exception',
                'Error fetching products',
                $e->getMessage(),
                $e->getTraceAsString(),
                []
            );
        }

        // Return original vars unchanged on error
        // This ensures OAuth continues to work even if product fetch fails
    }

    return $vars;
});

/**
 * Example Output
 *
 * When this hook is active, the OAuth2 /userinfo endpoint will return:
 *
 * {
 *   "sub": "123",
 *   "email": "user@example.com",
 *   "name": "John Doe",
 *   "roles": ["client"],
 *   "products": [
 *     {
 *       "id": "15",
 *       "name": "Premium eBook Access",
 *       "status": "Active",
 *       "expiry_date": "2025-12-31"
 *     },
 *     {
 *       "id": "23",
 *       "name": "Standard eBook Access",
 *       "status": "Active",
 *       "expiry_date": "2026-01-15"
 *     }
 *   ]
 * }
 *
 * Calibre-Web will use the products array to determine user permissions
 * based on configured product mappings.
 */

/**
 * Troubleshooting
 *
 * If products are not appearing in userinfo:
 *
 * 1. Check WHMCS Module Log:
 *    - Navigate to: Utilities → Logs → Module Log
 *    - Look for "OAuth Products Hook" entries
 *    - Check for any errors or exceptions
 *
 * 2. Verify Hook is Loaded:
 *    - Ensure file is in: /includes/hooks/oauth_products.php
 *    - Check file permissions: 644
 *    - Check PHP syntax: php -l oauth_products.php
 *
 * 3. Test OAuth Endpoint Directly:
 *    - Get an access token via OAuth flow
 *    - Call: GET https://whmcs.example.com/oauth/userinfo
 *    - Check if 'products' key exists in response
 *
 * 4. Check Database:
 *    - Verify user has products in tblhosting table
 *    - Check product status matches $includedStatuses
 *    - Ensure products are linked to tblproducts table
 *
 * 5. Enable Logging:
 *    - Set $enableLogging = true in configuration
 *    - Check Module Log for detailed information
 */
