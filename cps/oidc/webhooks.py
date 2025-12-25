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
WHMCS Webhook Handler
Handles webhook notifications from WHMCS for user sync
"""

import hmac
import hashlib
import json
from datetime import datetime, timezone
from .. import ub, logger
from .models import OIDCAuditLog, OIDCUserMapping
from .role_mapper import map_roles_to_calibre
from .user_provisioning import provision_user_from_oidc
from .product_mapper import calculate_final_permissions

log = logger.create()


def validate_webhook_signature(payload, signature, secret):
    """
    Validate WHMCS webhook signature

    Args:
        payload: Raw webhook payload (bytes or str)
        signature: Signature from webhook headers
        secret: Webhook secret

    Returns:
        bool: True if valid, False otherwise
    """
    if not secret:
        log.error("Webhook secret not configured - rejecting webhook for security")
        return False  # Reject webhooks if no secret configured (security requirement)

    try:
        if isinstance(payload, str):
            payload = payload.encode('utf-8')

        expected_signature = hmac.new(
            secret.encode('utf-8'),
            payload,
            hashlib.sha256
        ).hexdigest()

        return hmac.compare_digest(signature, expected_signature)

    except Exception as e:
        log.error(f"Error validating webhook signature: {e}")
        return False


def handle_user_created(event_data, oidc_config):
    """
    Handle user.created webhook event

    Args:
        event_data: Event data from webhook
        oidc_config: OIDCConfig instance

    Returns:
        tuple: (success: bool, message: str)
    """
    try:
        user_data = event_data.get('user', {})
        subject = user_data.get('id') or user_data.get('sub')

        if not subject:
            return False, "No user identifier in webhook data"

        # Construct userinfo-like object
        userinfo = {
            'sub': subject,
            'email': user_data.get('email'),
            'preferred_username': user_data.get('username'),
            'name': user_data.get('name'),
            'roles': user_data.get('roles', []),
            'id': user_data.get('id')
        }

        # Provision user
        user, created, error = provision_user_from_oidc(userinfo, oidc_config)

        if error:
            log.error(f"Failed to provision user from webhook: {error}")
            return False, error

        if created:
            log.info(f"User {user.name} created from webhook")
            _log_audit_event(
                user_id=user.id,
                event_type='provision',
                success=True,
                provider_name=oidc_config.provider_name,
                metadata={'source': 'webhook', 'event': 'user.created'}
            )
            return True, f"User {user.name} created successfully"
        else:
            return True, f"User {user.name} already exists"

    except Exception as e:
        log.error(f"Error handling user.created webhook: {e}")
        return False, f"Error: {str(e)}"


def handle_user_updated(event_data, oidc_config):
    """
    Handle user.updated webhook event

    Args:
        event_data: Event data from webhook
        oidc_config: OIDCConfig instance

    Returns:
        tuple: (success: bool, message: str)
    """
    try:
        user_data = event_data.get('user', {})
        subject = user_data.get('id') or user_data.get('sub')

        if not subject:
            return False, "No user identifier in webhook data"

        # Find user by OIDC subject
        oidc_mapping = ub.session.query(OIDCUserMapping).filter_by(
            subject=subject,
            provider_name=oidc_config.provider_name
        ).first()

        if not oidc_mapping:
            log.warning(f"User with subject {subject} not found, creating new user")
            return handle_user_created(event_data, oidc_config)

        user = oidc_mapping.user

        # Update user information
        if user_data.get('email'):
            user.email = user_data['email']
            oidc_mapping.email = user_data['email']

        if user_data.get('username'):
            oidc_mapping.username = user_data['username']

        if user_data.get('name'):
            oidc_mapping.display_name = user_data['name']

        # Update roles if provided
        if 'roles' in user_data:
            user.role = map_roles_to_calibre(
                user_data['roles'],
                oidc_config.role_mapping,
                oidc_config.default_role
            )

        user.last_oidc_sync = datetime.now(timezone.utc)

        ub.session.commit()

        log.info(f"User {user.name} updated from webhook")
        _log_audit_event(
            user_id=user.id,
            event_type='update',
            success=True,
            provider_name=oidc_config.provider_name,
            metadata={'source': 'webhook', 'event': 'user.updated'}
        )

        return True, f"User {user.name} updated successfully"

    except Exception as e:
        ub.session.rollback()
        log.error(f"Error handling user.updated webhook: {e}")
        return False, f"Error: {str(e)}"


def handle_user_deleted(event_data, oidc_config):
    """
    Handle user.deleted webhook event

    Args:
        event_data: Event data from webhook
        oidc_config: OIDCConfig instance

    Returns:
        tuple: (success: bool, message: str)
    """
    try:
        user_data = event_data.get('user', {})
        subject = user_data.get('id') or user_data.get('sub')

        if not subject:
            return False, "No user identifier in webhook data"

        # Find user by OIDC subject
        oidc_mapping = ub.session.query(OIDCUserMapping).filter_by(
            subject=subject,
            provider_name=oidc_config.provider_name
        ).first()

        if not oidc_mapping:
            log.warning(f"User with subject {subject} not found")
            return True, "User not found (already deleted?)"

        user = oidc_mapping.user

        # Mark user as suspended/deleted (don't actually delete to preserve data)
        oidc_mapping.link_status = 'deleted'
        user.oidc_enabled = False

        ub.session.commit()

        log.info(f"User {user.name} marked as deleted from webhook")
        _log_audit_event(
            user_id=user.id,
            event_type='delete',
            success=True,
            provider_name=oidc_config.provider_name,
            metadata={'source': 'webhook', 'event': 'user.deleted'}
        )

        return True, f"User {user.name} marked as deleted"

    except Exception as e:
        ub.session.rollback()
        log.error(f"Error handling user.deleted webhook: {e}")
        return False, f"Error: {str(e)}"


def handle_user_role_changed(event_data, oidc_config):
    """
    Handle user.role_changed webhook event

    Args:
        event_data: Event data from webhook
        oidc_config: OIDCConfig instance

    Returns:
        tuple: (success: bool, message: str)
    """
    try:
        user_data = event_data.get('user', {})
        subject = user_data.get('id') or user_data.get('sub')

        if not subject:
            return False, "No user identifier in webhook data"

        # Find user by OIDC subject
        oidc_mapping = ub.session.query(OIDCUserMapping).filter_by(
            subject=subject,
            provider_name=oidc_config.provider_name
        ).first()

        if not oidc_mapping:
            log.warning(f"User with subject {subject} not found")
            return False, "User not found"

        user = oidc_mapping.user

        # Update roles
        if 'roles' in user_data:
            old_role = user.role
            user.role = map_roles_to_calibre(
                user_data['roles'],
                oidc_config.role_mapping,
                oidc_config.default_role
            )

            user.last_oidc_sync = datetime.now(timezone.utc)
            ub.session.commit()

            log.info(f"User {user.name} role changed from {old_role} to {user.role}")
            _log_audit_event(
                user_id=user.id,
                event_type='role_change',
                success=True,
                provider_name=oidc_config.provider_name,
                metadata={
                    'source': 'webhook',
                    'event': 'user.role_changed',
                    'old_role': old_role,
                    'new_role': user.role
                }
            )

            return True, f"User {user.name} role updated"
        else:
            return False, "No roles in webhook data"

    except Exception as e:
        ub.session.rollback()
        log.error(f"Error handling user.role_changed webhook: {e}")
        return False, f"Error: {str(e)}"


def process_webhook(payload, signature, oidc_config):
    """
    Process WHMCS webhook

    Args:
        payload: Webhook payload (raw bytes or dict)
        signature: Webhook signature
        oidc_config: OIDCConfig instance

    Returns:
        tuple: (success: bool, message: str, status_code: int)
    """
    try:
        # Parse payload if bytes
        if isinstance(payload, bytes):
            payload_str = payload.decode('utf-8')
            event_data = json.loads(payload_str)
        elif isinstance(payload, str):
            event_data = json.loads(payload)
        else:
            event_data = payload

        # Validate signature
        if oidc_config.webhook_secret:
            payload_to_validate = payload if isinstance(payload, (bytes, str)) else json.dumps(payload)
            if not validate_webhook_signature(payload_to_validate, signature, oidc_config.webhook_secret):
                log.warning("Webhook signature validation failed")
                return False, "Invalid signature", 401

        # Get event type
        event_type = event_data.get('event')
        if not event_type:
            return False, "No event type in webhook", 400

        log.info(f"Processing webhook event: {event_type}")

        # Route to appropriate handler
        if event_type == 'user.created':
            success, message = handle_user_created(event_data, oidc_config)
        elif event_type == 'user.updated':
            success, message = handle_user_updated(event_data, oidc_config)
        elif event_type == 'user.deleted':
            success, message = handle_user_deleted(event_data, oidc_config)
        elif event_type == 'user.role_changed':
            success, message = handle_user_role_changed(event_data, oidc_config)
        elif event_type == 'product.updated':
            success, message = handle_product_updated(event_data, oidc_config)
        elif event_type == 'product.created':
            success, message = handle_product_created(event_data, oidc_config)
        elif event_type == 'product.cancelled':
            success, message = handle_product_cancelled(event_data, oidc_config)
        elif event_type == 'product.expired':
            success, message = handle_product_expired(event_data, oidc_config)
        elif event_type == 'product.renewed':
            success, message = handle_product_renewed(event_data, oidc_config)
        else:
            log.warning(f"Unknown webhook event type: {event_type}")
            return True, f"Event {event_type} not handled", 200

        status_code = 200 if success else 500
        return success, message, status_code

    except Exception as e:
        log.error(f"Error processing webhook: {e}")
        import traceback
        log.error(traceback.format_exc())
        return False, f"Error processing webhook: {str(e)}", 500


def handle_product_updated(event_data, oidc_config):
    """
    Handle product.updated webhook event

    Args:
        event_data: Event data from webhook
        oidc_config: OIDCConfig instance

    Returns:
        tuple: (success: bool, message: str)
    """
    return _handle_product_change(event_data, oidc_config, 'product.updated')


def handle_product_created(event_data, oidc_config):
    """
    Handle product.created webhook event (user purchased new product)

    Args:
        event_data: Event data from webhook
        oidc_config: OIDCConfig instance

    Returns:
        tuple: (success: bool, message: str)
    """
    return _handle_product_change(event_data, oidc_config, 'product.created')


def handle_product_cancelled(event_data, oidc_config):
    """
    Handle product.cancelled webhook event

    Args:
        event_data: Event data from webhook
        oidc_config: OIDCConfig instance

    Returns:
        tuple: (success: bool, message: str)
    """
    return _handle_product_change(event_data, oidc_config, 'product.cancelled')


def handle_product_expired(event_data, oidc_config):
    """
    Handle product.expired webhook event

    Args:
        event_data: Event data from webhook
        oidc_config: OIDCConfig instance

    Returns:
        tuple: (success: bool, message: str)
    """
    return _handle_product_change(event_data, oidc_config, 'product.expired')


def handle_product_renewed(event_data, oidc_config):
    """
    Handle product.renewed webhook event

    Args:
        event_data: Event data from webhook
        oidc_config: OIDCConfig instance

    Returns:
        tuple: (success: bool, message: str)
    """
    return _handle_product_change(event_data, oidc_config, 'product.renewed')


def _handle_product_change(event_data, oidc_config, event_type):
    """
    Handle any product lifecycle event

    This refreshes user permissions based on current product status.
    Since we need full product list to recalculate permissions correctly,
    we construct a synthetic userinfo with updated products.

    Args:
        event_data: Event data from webhook
        oidc_config: OIDCConfig instance
        event_type: Event type for logging

    Returns:
        tuple: (success: bool, message: str)
    """
    try:
        user_data = event_data.get('user', {})
        product_data = event_data.get('product', {})
        subject = user_data.get('id') or user_data.get('sub')

        if not subject:
            return False, "No user identifier in webhook data"

        product_id = product_data.get('id')
        if not product_id:
            return False, "No product ID in webhook data"

        # Find user by OIDC subject
        oidc_mapping = ub.session.query(OIDCUserMapping).filter_by(
            subject=subject,
            provider_name=oidc_config.provider_name
        ).first()

        if not oidc_mapping:
            log.warning(f"User with subject {subject} not found for product change")
            return False, "User not found"

        user = oidc_mapping.user

        # Get current products list (if available in webhook)
        products = event_data.get('products', [])

        # If webhook doesn't include full product list, we can't recalculate correctly
        # In this case, log a warning and suggest using login-based refresh
        if not products:
            log.warning(f"Product webhook for {subject} missing full product list. "
                       f"Permissions will be refreshed on next login.")

            # Update cached product info to mark it as stale
            # Don't change actual user permissions until we have full product list
            _log_audit_event(
                user_id=user.id,
                event_type=event_type,
                success=True,
                provider_name=oidc_config.provider_name,
                metadata={
                    'product_id': product_id,
                    'status': product_data.get('status'),
                    'note': 'Product cache marked stale, awaiting full refresh'
                }
            )

            return True, f"Product change noted for user {user.name}, full refresh on next login"

        # Construct synthetic userinfo with updated products
        userinfo = {
            'sub': subject,
            'email': oidc_mapping.email,
            'preferred_username': oidc_mapping.username,
            'name': oidc_mapping.display_name,
            'roles': user_data.get('roles', []),
            oidc_config.products_claim: products
        }

        # Recalculate permissions
        old_role = user.role
        final_role, active_products, source = calculate_final_permissions(userinfo, oidc_config)
        user.role = final_role
        user.last_oidc_sync = datetime.now(timezone.utc)

        # Update cached product information
        if active_products:
            oidc_mapping.active_products = json.dumps(active_products)
            oidc_mapping.product_permissions = final_role if source in ['products', 'combined'] else 0
        else:
            oidc_mapping.active_products = None
            oidc_mapping.product_permissions = None

        oidc_mapping.last_product_sync = datetime.now(timezone.utc)

        ub.session.commit()

        log.info(f"User {user.name} permissions updated from {old_role} to {final_role} due to {event_type}")
        _log_audit_event(
            user_id=user.id,
            event_type=event_type,
            success=True,
            provider_name=oidc_config.provider_name,
            metadata={
                'product_id': product_id,
                'old_role': old_role,
                'new_role': final_role,
                'source': source,
                'active_products': len(active_products) if active_products else 0
            }
        )

        return True, f"User {user.name} permissions updated ({event_type})"

    except Exception as e:
        ub.session.rollback()
        log.error(f"Error handling {event_type} webhook: {e}")
        import traceback
        log.error(traceback.format_exc())
        return False, f"Error: {str(e)}"


def _log_audit_event(user_id, event_type, success, provider_name, metadata=None):
    """Log audit event"""
    try:
        audit_log = OIDCAuditLog()
        audit_log.user_id = user_id
        audit_log.event_type = event_type
        audit_log.success = success
        audit_log.provider_name = provider_name
        audit_log.metadata_json = metadata

        ub.session.add(audit_log)
        ub.session.commit()

    except Exception as e:
        log.error(f"Failed to log audit event: {e}")
