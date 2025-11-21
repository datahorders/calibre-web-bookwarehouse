# -*- coding: utf-8 -*-

#  This file is part of the Calibre-Web (https://github.com/janeczku/calibre-web)
#    Copyright (C) 2025 OzzieIsaacs
#
#  This program is free software: you can redistribute it and/or modify
#  it under the terms of the GNU General Public License as published by
#  the Free Software Foundation, either version 3 of the License, or
#  (at your option) any later version.
#
#  This program is distributed in the hope that it will be useful,
#  but WITHOUT ANY WARRANTY; without even the implied warranty of
#  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#  GNU General Public License for more details.
#
#  You should have received a copy of the GNU General Public License
#  along with this program. If not, see <http://www.gnu.org/licenses/>.

"""
Product Permission Mapping for OIDC
Calculates Calibre-Web permissions based on WHMCS products
"""

import json
from datetime import datetime, timezone
from dateutil import parser as date_parser
from .. import ub, logger
from .product_models import OIDCProductMapping
from .role_mapper import map_roles_to_calibre

log = logger.create()


def calculate_product_permissions(products, oidc_config):
    """
    Calculate Calibre-Web permissions based on WHMCS products

    Args:
        products: List of product dictionaries from OIDC userinfo
        oidc_config: OIDCConfig instance

    Returns:
        tuple: (combined_role: int, active_products: list)

    Example:
        products = [
            {"id": "42", "status": "Active", "nextduedate": "2025-12-31"},
            {"id": "57", "status": "Suspended"}
        ]
        role, active = calculate_product_permissions(products, config)
    """
    if not products:
        log.debug("No products provided")
        return 0, []

    # Normalize products to list if single dict
    if isinstance(products, dict):
        products = [products]

    # Fetch all product mappings for this provider
    product_mappings = _get_product_mappings(oidc_config.provider_name)
    if not product_mappings:
        log.warning(f"No product mappings configured for provider {oidc_config.provider_name}")
        return 0, []

    # Create lookup dict for faster access
    mapping_dict = {pm.product_id: pm for pm in product_mappings}

    active_products = []
    now = datetime.now(timezone.utc)

    # Filter and validate products
    for product in products:
        product_id = str(product.get('id', ''))
        if not product_id:
            log.debug("Product missing 'id' field, skipping")
            continue

        # Check if we have a mapping for this product
        mapping = mapping_dict.get(product_id)
        if not mapping:
            log.debug(f"No mapping found for product ID {product_id}, skipping")
            continue

        # Check product status
        product_status = product.get('status', '')
        if mapping.require_active:
            if product_status not in ['Active']:
                log.debug(f"Product {product_id} has status '{product_status}', skipping (require_active=True)")
                continue

        # Check product expiry
        if mapping.check_expiry:
            nextduedate = product.get('nextduedate')
            if nextduedate:
                try:
                    expiry_date = _parse_date(nextduedate)
                    if expiry_date and expiry_date < now:
                        log.debug(f"Product {product_id} expired on {nextduedate}, skipping")
                        continue
                except Exception as e:
                    log.warning(f"Failed to parse expiry date '{nextduedate}' for product {product_id}: {e}")
                    # Continue anyway if parsing fails

        # Product is valid
        active_products.append({
            'product_id': product_id,
            'product_name': product.get('name', mapping.product_name),
            'status': product_status,
            'nextduedate': product.get('nextduedate'),
            'role': mapping.calibre_role,
            'priority': mapping.priority,
            'cached_at': datetime.now(timezone.utc).isoformat()
        })

        log.debug(f"Product {product_id} ({mapping.product_name}) is valid, role={mapping.calibre_role}, priority={mapping.priority}")

    # Sort by priority (highest first)
    active_products.sort(key=lambda p: p['priority'], reverse=True)

    # Combine permissions using OR operation (additive)
    combined_role = 0
    for product in active_products:
        combined_role |= product['role']
        log.debug(f"Added product {product['product_id']} role {product['role']}, combined={combined_role}")

    log.info(f"Calculated product permissions: {len(active_products)} active products, final role={combined_role}")
    return combined_role, active_products


def calculate_final_permissions(userinfo, oidc_config):
    """
    Calculate final user permissions combining products and roles

    Args:
        userinfo: User information from OIDC provider
        oidc_config: OIDCConfig instance

    Returns:
        tuple: (final_role: int, active_products: list, source: str)

    The source indicates how permissions were determined:
    - 'products': Permissions from products only
    - 'roles': Permissions from roles only (fallback)
    - 'combined': Permissions from both products and roles
    - 'default': Default role used (no products or roles)
    """
    product_role = 0
    role_role = 0
    active_products = []

    # Step 1: Calculate role-based permissions
    roles = userinfo.get(oidc_config.roles_claim, [])
    if roles:
        role_role = map_roles_to_calibre(
            roles,
            oidc_config.role_mapping,
            oidc_config.default_role
        )
        log.debug(f"Role-based permissions: {role_role}")

    # Step 2: Calculate product-based permissions (if enabled)
    if oidc_config.enable_product_mapping:
        products = userinfo.get(oidc_config.products_claim, [])
        if products:
            product_role, active_products = calculate_product_permissions(products, oidc_config)
            log.debug(f"Product-based permissions: {product_role}")

    # Step 3: Combine based on mode
    if product_role == 0 and oidc_config.fallback_to_role_mapping:
        # No valid products, use role-based or default
        final_role = role_role if role_role > 0 else oidc_config.default_role
        source = 'roles' if role_role > 0 else 'default'
        log.info(f"No product permissions, using {source}: {final_role}")
        return final_role, active_products, source

    # Determine final role based on permission mode
    mode = oidc_config.product_permission_mode

    if mode == 'replace':
        # Products replace roles
        if product_role > 0:
            final_role = product_role
            source = 'products'
        else:
            final_role = role_role if role_role > 0 else oidc_config.default_role
            source = 'roles' if role_role > 0 else 'default'

    elif mode == 'combine':
        # Products OR'd with roles (additive)
        final_role = product_role | role_role
        if final_role == 0:
            final_role = oidc_config.default_role
            source = 'default'
        else:
            source = 'combined'

    elif mode == 'products_only':
        # Products only, ignore roles
        final_role = product_role if product_role > 0 else oidc_config.default_role
        source = 'products' if product_role > 0 else 'default'

    else:
        # Unknown mode, use default
        log.warning(f"Unknown product_permission_mode '{mode}', using default")
        final_role = oidc_config.default_role
        source = 'default'

    log.info(f"Final permissions: role={final_role}, source={source}, mode={mode}")
    return final_role, active_products, source


def _get_product_mappings(provider_name):
    """
    Get all product mappings for a provider

    Args:
        provider_name: Provider name

    Returns:
        list: List of OIDCProductMapping objects
    """
    try:
        mappings = ub.session.query(OIDCProductMapping).filter_by(
            provider_name=provider_name
        ).all()
        return mappings
    except Exception as e:
        log.error(f"Failed to fetch product mappings: {e}")
        return []


def get_product_mapping(product_id, provider_name='WHMCS'):
    """
    Get product mapping for a specific product ID

    Args:
        product_id: Product ID
        provider_name: Provider name

    Returns:
        OIDCProductMapping or None
    """
    try:
        mapping = ub.session.query(OIDCProductMapping).filter_by(
            provider_name=provider_name,
            product_id=str(product_id)
        ).first()
        return mapping
    except Exception as e:
        log.error(f"Failed to fetch product mapping for {product_id}: {e}")
        return None


def create_product_mapping(product_id, product_name, calibre_role, provider_name='WHMCS',
                          priority=0, require_active=True, check_expiry=True,
                          product_description=None):
    """
    Create a new product mapping

    Args:
        product_id: Product ID
        product_name: Product name
        calibre_role: Calibre-Web role bit-flag
        provider_name: Provider name
        priority: Priority (higher = more important)
        require_active: Require Active status
        check_expiry: Check expiration date
        product_description: Product description

    Returns:
        tuple: (success: bool, mapping: OIDCProductMapping or None, error: str or None)
    """
    try:
        # Check if already exists
        existing = get_product_mapping(product_id, provider_name)
        if existing:
            return False, None, f"Product mapping for {product_id} already exists"

        mapping = OIDCProductMapping()
        mapping.provider_name = provider_name
        mapping.product_id = str(product_id)
        mapping.product_name = product_name
        mapping.product_description = product_description
        mapping.calibre_role = calibre_role
        mapping.priority = priority
        mapping.require_active = require_active
        mapping.check_expiry = check_expiry

        ub.session.add(mapping)
        ub.session.commit()

        log.info(f"Created product mapping: {product_id} -> role {calibre_role}")
        return True, mapping, None

    except Exception as e:
        ub.session.rollback()
        log.error(f"Failed to create product mapping: {e}")
        return False, None, str(e)


def update_product_mapping(product_id, provider_name='WHMCS', **kwargs):
    """
    Update an existing product mapping

    Args:
        product_id: Product ID
        provider_name: Provider name
        **kwargs: Fields to update

    Returns:
        tuple: (success: bool, mapping: OIDCProductMapping or None, error: str or None)
    """
    try:
        mapping = get_product_mapping(product_id, provider_name)
        if not mapping:
            return False, None, f"Product mapping for {product_id} not found"

        # Update allowed fields
        allowed_fields = ['product_name', 'product_description', 'calibre_role',
                         'priority', 'require_active', 'check_expiry']

        for field, value in kwargs.items():
            if field in allowed_fields:
                setattr(mapping, field, value)

        mapping.updated_at = datetime.now(timezone.utc)
        ub.session.commit()

        log.info(f"Updated product mapping: {product_id}")
        return True, mapping, None

    except Exception as e:
        ub.session.rollback()
        log.error(f"Failed to update product mapping: {e}")
        return False, None, str(e)


def delete_product_mapping(product_id, provider_name='WHMCS'):
    """
    Delete a product mapping

    Args:
        product_id: Product ID
        provider_name: Provider name

    Returns:
        tuple: (success: bool, error: str or None)
    """
    try:
        mapping = get_product_mapping(product_id, provider_name)
        if not mapping:
            return False, f"Product mapping for {product_id} not found"

        ub.session.delete(mapping)
        ub.session.commit()

        log.info(f"Deleted product mapping: {product_id}")
        return True, None

    except Exception as e:
        ub.session.rollback()
        log.error(f"Failed to delete product mapping: {e}")
        return False, str(e)


def get_all_product_mappings(provider_name='WHMCS'):
    """
    Get all product mappings for a provider

    Args:
        provider_name: Provider name

    Returns:
        list: List of product mapping dictionaries
    """
    try:
        mappings = _get_product_mappings(provider_name)
        return [m.to_dict() for m in mappings]
    except Exception as e:
        log.error(f"Failed to fetch all product mappings: {e}")
        return []


def _parse_date(date_string):
    """
    Parse date string to datetime object

    Supports various formats:
    - ISO 8601: 2025-12-31, 2025-12-31T23:59:59Z
    - WHMCS format: 2025-12-31
    - Timestamp: 1735689599

    Args:
        date_string: Date string

    Returns:
        datetime object (timezone-aware) or None
    """
    if not date_string:
        return None

    try:
        # Try parsing as timestamp first
        if isinstance(date_string, (int, float)):
            return datetime.fromtimestamp(date_string, tz=timezone.utc)

        # Try parsing as string
        if isinstance(date_string, str):
            # Handle timestamp as string
            try:
                timestamp = int(date_string)
                return datetime.fromtimestamp(timestamp, tz=timezone.utc)
            except ValueError:
                pass

            # Use dateutil parser for flexible parsing
            parsed = date_parser.parse(date_string)

            # Ensure timezone-aware
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)

            return parsed

    except Exception as e:
        log.warning(f"Failed to parse date '{date_string}': {e}")
        return None
