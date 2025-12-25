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
User Provisioning for OIDC
Handles automatic user creation and updates from WHMCS
"""

import secrets
import json
from datetime import datetime, timezone
from werkzeug.security import generate_password_hash
from sqlalchemy.exc import IntegrityError
from .. import ub, constants, logger
from .models import OIDCUserMapping
from .role_mapper import map_roles_to_calibre
from .product_mapper import calculate_final_permissions

log = logger.create()


def provision_user_from_oidc(userinfo, oidc_config):
    """
    Provision or update user from OIDC userinfo

    Args:
        userinfo: User information from OIDC provider
        oidc_config: OIDCConfig instance

    Returns:
        tuple: (user: User or None, created: bool, error: str or None)
    """
    try:
        subject = userinfo.get('sub')
        if not subject:
            return None, False, "No 'sub' claim in userinfo"

        email = userinfo.get(oidc_config.email_claim, '')
        username = userinfo.get(oidc_config.username_claim) or email.split('@')[0]
        display_name = userinfo.get(oidc_config.name_claim) or username
        roles = userinfo.get(oidc_config.roles_claim, [])
        provider_user_id = userinfo.get('id') or subject

        # Check if user already exists (by OIDC subject)
        oidc_mapping = ub.session.query(OIDCUserMapping).filter_by(
            subject=subject,
            provider_name=oidc_config.provider_name
        ).first()

        if oidc_mapping:
            # Update existing user
            user = oidc_mapping.user

            if oidc_config.update_user_on_login:
                log.info(f"Updating user {username} from OIDC")
                user.email = email
                user.name = username
                user.last_oidc_sync = datetime.now(timezone.utc)

                # Calculate permissions (products + roles)
                final_role, active_products, source = calculate_final_permissions(userinfo, oidc_config)
                user.role = final_role

                # Update OIDC mapping with product information
                oidc_mapping.last_login_at = datetime.now(timezone.utc)
                oidc_mapping.login_count += 1
                oidc_mapping.email = email
                oidc_mapping.username = username
                oidc_mapping.display_name = display_name

                # Cache product information
                if active_products:
                    oidc_mapping.active_products = json.dumps(active_products)
                    oidc_mapping.product_permissions = final_role if source in ['products', 'combined'] else 0
                    oidc_mapping.last_product_sync = datetime.now(timezone.utc)
                    log.info(f"User {username} has {len(active_products)} active products, permissions from {source}")
                else:
                    oidc_mapping.active_products = None
                    oidc_mapping.product_permissions = None
                    log.debug(f"User {username} has no active products, permissions from {source}")

                try:
                    ub.session.commit()
                except IntegrityError as ie:
                    ub.session.rollback()
                    log.error(f"Failed to update user {username}: {ie}")
                    return None, False, f"Failed to update user: {str(ie)}"

            log.info(f"User {username} logged in via OIDC")
            return user, False, None

        else:
            # Check if auto-provisioning is enabled
            if not oidc_config.auto_provision_users:
                log.warning(f"Auto-provisioning disabled, user {username} not created")
                return None, False, "User does not exist and auto-provisioning is disabled"

            # Check if user with this email already exists (for account linking)
            existing_user = ub.session.query(ub.User).filter(
                ub.User.email.ilike(email)
            ).first()

            # Calculate permissions for new/linked user
            final_role, active_products, source = calculate_final_permissions(userinfo, oidc_config)

            if existing_user:
                # Security check: only link if email is verified by the OIDC provider
                email_verified = userinfo.get('email_verified', False)
                if not email_verified:
                    log.warning(f"Refusing to link unverified email {email} to existing user {existing_user.name}")
                    return None, False, "Cannot link account: email not verified by OIDC provider"

                log.info(f"Linking existing user {existing_user.name} to OIDC account (email verified)")
                user = existing_user

                # Update user to OIDC account
                user.oidc_enabled = True
                user.oidc_subject = subject
                user.account_source = 'oidc'
                user.last_oidc_sync = datetime.now(timezone.utc)

                # Update permissions
                user.role = final_role
            else:
                # Create new user
                log.info(f"Creating new user {username} from OIDC")

                user = ub.User()
                user.name = username
                user.email = email
                # Generate secure random password (user won't use it, OIDC only)
                user.password = generate_password_hash(secrets.token_urlsafe(32))
                user.role = final_role
                user.sidebar_view = constants.ADMIN_USER_SIDEBAR if (user.role & constants.ROLE_ADMIN) else constants.DETAIL_RANDOM
                user.locale = 'en'
                user.account_source = 'oidc'
                user.oidc_enabled = True
                user.oidc_subject = subject
                user.last_oidc_sync = datetime.now(timezone.utc)

            try:
                if not existing_user:
                    ub.session.add(user)
                ub.session.flush()

                # Create OIDC mapping
                oidc_mapping = OIDCUserMapping()
                oidc_mapping.user_id = user.id
                oidc_mapping.provider_name = oidc_config.provider_name
                oidc_mapping.subject = subject
                oidc_mapping.provider_user_id = provider_user_id
                oidc_mapping.email = email
                oidc_mapping.username = username
                oidc_mapping.display_name = display_name
                oidc_mapping.first_login_at = datetime.now(timezone.utc)
                oidc_mapping.last_login_at = datetime.now(timezone.utc)
                oidc_mapping.login_count = 1
                oidc_mapping.link_status = 'active'

                # Cache product information
                if active_products:
                    oidc_mapping.active_products = json.dumps(active_products)
                    oidc_mapping.product_permissions = final_role if source in ['products', 'combined'] else 0
                    oidc_mapping.last_product_sync = datetime.now(timezone.utc)
                    log.info(f"New user {username} provisioned with {len(active_products)} active products")

                ub.session.add(oidc_mapping)
                ub.session.commit()

                log.info(f"User {username} provisioned successfully from OIDC")
                return user, not existing_user, None

            except IntegrityError as ie:
                ub.session.rollback()
                log.error(f"Failed to provision user {username}: {ie}")

                # Try with modified username if username conflict
                if 'UNIQUE constraint failed: user.name' in str(ie):
                    log.info(f"Username {username} exists, trying with OIDC suffix")
                    user.name = f"{username}_oidc"
                    try:
                        ub.session.add(user)
                        ub.session.flush()

                        oidc_mapping.user_id = user.id
                        ub.session.add(oidc_mapping)
                        ub.session.commit()

                        log.info(f"User {user.name} provisioned with modified username")
                        return user, True, None
                    except IntegrityError as ie2:
                        ub.session.rollback()
                        log.error(f"Failed again to provision user: {ie2}")
                        return None, False, f"Failed to create user: {str(ie2)}"

                return None, False, f"Failed to create user: {str(ie)}"

    except Exception as e:
        ub.session.rollback()
        log.error(f"Error provisioning user from OIDC: {e}")
        import traceback
        log.error(traceback.format_exc())
        return None, False, f"Error provisioning user: {str(e)}"


def unlink_oidc_account(user_id, provider_name='WHMCS'):
    """
    Unlink OIDC account from user

    Args:
        user_id: User ID
        provider_name: Provider name

    Returns:
        tuple: (success: bool, message: str)
    """
    try:
        oidc_mapping = ub.session.query(OIDCUserMapping).filter_by(
            user_id=user_id,
            provider_name=provider_name
        ).first()

        if not oidc_mapping:
            return False, "OIDC account not linked"

        user = oidc_mapping.user
        user.oidc_enabled = False
        user.oidc_subject = None
        user.account_source = 'local'

        ub.session.delete(oidc_mapping)
        ub.session.commit()

        log.info(f"OIDC account unlinked for user {user.name}")
        return True, "OIDC account unlinked successfully"

    except Exception as e:
        ub.session.rollback()
        log.error(f"Failed to unlink OIDC account for user {user_id}: {e}")
        return False, f"Failed to unlink account: {str(e)}"
