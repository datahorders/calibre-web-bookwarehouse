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
OIDC Configuration Management
"""

import json
import requests
from datetime import datetime, timezone
from cryptography.fernet import Fernet
from .. import ub, config, logger
from .models import OIDCConfig as OIDCConfigModel

log = logger.create()


class OIDCConfig:
    """OIDC Configuration Manager"""

    def __init__(self, db_config=None):
        """
        Initialize OIDC configuration

        Args:
            db_config: OIDCConfigModel instance from database
        """
        if db_config:
            self.id = db_config.id
            self.provider_name = db_config.provider_name
            self.enabled = db_config.enabled
            self.issuer_url = db_config.issuer_url
            self.authorization_endpoint = db_config.authorization_endpoint
            self.token_endpoint = db_config.token_endpoint
            self.userinfo_endpoint = db_config.userinfo_endpoint
            self.jwks_uri = db_config.jwks_uri
            self.end_session_endpoint = db_config.end_session_endpoint
            self.client_id = db_config.client_id
            self.client_secret = self._decrypt_secret(db_config.client_secret_encrypted)
            self.redirect_uri = db_config.redirect_uri
            self.post_logout_redirect_uri = db_config.post_logout_redirect_uri
            self.scopes = db_config.scopes.split() if db_config.scopes else ['openid', 'profile', 'email']
            self.auto_provision_users = db_config.auto_provision_users
            self.update_user_on_login = db_config.update_user_on_login
            self.username_claim = db_config.username_claim
            self.email_claim = db_config.email_claim
            self.name_claim = db_config.name_claim
            self.roles_claim = db_config.roles_claim
            self.role_mapping = db_config.role_mapping_json or {}
            self.default_role = db_config.default_role
            self.products_claim = db_config.products_claim or 'products'
            self.enable_product_mapping = db_config.enable_product_mapping
            self.product_permission_mode = db_config.product_permission_mode or 'replace'
            self.fallback_to_role_mapping = db_config.fallback_to_role_mapping
            self.require_https = db_config.require_https
            self.token_endpoint_auth_method = db_config.token_endpoint_auth_method
            self.webhook_secret = self._decrypt_secret(db_config.webhook_secret_encrypted) if db_config.webhook_secret_encrypted else None
            self.webhook_enabled = db_config.webhook_enabled
            self.last_discovery_at = db_config.last_discovery_at
        else:
            # Default configuration
            self.id = None
            self.provider_name = 'WHMCS'
            self.enabled = False
            self.issuer_url = ''
            self.authorization_endpoint = None
            self.token_endpoint = None
            self.userinfo_endpoint = None
            self.jwks_uri = None
            self.end_session_endpoint = None
            self.client_id = ''
            self.client_secret = ''
            self.redirect_uri = ''
            self.post_logout_redirect_uri = ''
            self.scopes = ['openid', 'profile', 'email', 'roles']
            self.auto_provision_users = True
            self.update_user_on_login = True
            self.username_claim = 'preferred_username'
            self.email_claim = 'email'
            self.name_claim = 'name'
            self.roles_claim = 'roles'
            self.role_mapping = {
                "admin": 479,  # All permissions (Admin + Download + Upload + Edit + Passwd + EditShelfs + DeleteBooks + Viewer)
                "user": 338,   # Standard user (Download + Viewer + Passwd + EditShelfs)
                "guest": 256   # View only (Viewer)
            }
            self.default_role = 338  # Standard user permissions
            self.products_claim = 'products'
            self.enable_product_mapping = False
            self.product_permission_mode = 'replace'
            self.fallback_to_role_mapping = True
            self.require_https = True
            self.token_endpoint_auth_method = 'client_secret_post'
            self.webhook_secret = None
            self.webhook_enabled = False
            self.last_discovery_at = None

    @staticmethod
    def _get_uuid_secret():
        """Get or generate the UUID secret for key derivation"""
        import uuid
        secret = config.config_calibre_uuid
        if not secret:
            # Auto-generate UUID for API-only installations (no Calibre library)
            secret = str(uuid.uuid4())
            config.config_calibre_uuid = secret
            try:
                ub.session.commit()
                log.info("Generated new UUID for OIDC encryption")
            except Exception as e:
                log.warning(f"Could not persist generated UUID: {e}")
        return secret

    @staticmethod
    def _derive_key(secret, salt, iterations):
        """Derive encryption key using PBKDF2"""
        from base64 import urlsafe_b64encode
        from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
        from cryptography.hazmat.primitives import hashes

        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=iterations,
        )
        return urlsafe_b64encode(kdf.derive(secret.encode()))

    @staticmethod
    def _get_encryption_key():
        """Get encryption key for secrets using PBKDF2 key derivation"""
        secret = OIDCConfig._get_uuid_secret()
        # Use PBKDF2 with static salt for deterministic key derivation
        # Note: Static salt is a security trade-off for key reproducibility
        salt = b'calibre_web_oidc_secrets_v2'
        return OIDCConfig._derive_key(secret, salt, 600000)  # OWASP 2023 recommendation

    @staticmethod
    def _get_legacy_encryption_key():
        """Get legacy encryption key (v1) for backwards compatibility"""
        secret = OIDCConfig._get_uuid_secret()
        salt = b'calibre_web_oidc_secrets_v1'
        return OIDCConfig._derive_key(secret, salt, 100000)

    def _encrypt_secret(self, secret):
        """Encrypt a secret value (always uses current key version)"""
        if not secret:
            return None
        f = Fernet(self._get_encryption_key())
        return f.encrypt(secret.encode()).decode()

    def _decrypt_secret(self, encrypted_secret):
        """Decrypt a secret value (tries current key, falls back to legacy)"""
        if not encrypted_secret:
            return None
        # Try current key first
        try:
            f = Fernet(self._get_encryption_key())
            return f.decrypt(encrypted_secret.encode()).decode()
        except Exception:
            pass
        # Fall back to legacy key for existing installations
        try:
            f = Fernet(self._get_legacy_encryption_key())
            decrypted = f.decrypt(encrypted_secret.encode()).decode()
            log.info("Decrypted secret using legacy key - will re-encrypt on next save")
            return decrypted
        except Exception as e:
            log.error(f"Failed to decrypt secret with both keys: {e}")
            return None

    def discover_endpoints(self):
        """
        Discover OIDC endpoints from well-known configuration

        Tries multiple discovery paths:
        1. If user provided full discovery URL, try it directly
        2. Standard: /.well-known/openid-configuration
        3. WHMCS: /oauth/openid-configuration.php

        Returns:
            tuple: (success: bool, message: str)
        """
        if not self.issuer_url:
            return False, "Issuer URL is required"

        base_url = self.issuer_url.rstrip('/')

        # Check if user entered a full discovery URL
        discovery_indicators = [
            'openid-configuration',
            '.well-known',
            '/oauth/',
        ]
        is_full_discovery_url = any(indicator in base_url.lower() for indicator in discovery_indicators)

        # Build list of URLs to try
        discovery_urls = []

        if is_full_discovery_url:
            # User entered full URL - try it first
            discovery_urls.append(base_url)
            log.info(f"Detected full discovery URL: {base_url}")

            # Also extract base URL for fallback attempts
            from urllib.parse import urlparse
            parsed = urlparse(base_url)
            # Try to find the base by removing known discovery paths
            path = parsed.path
            for suffix in ['/.well-known/openid-configuration', '/oauth/openid-configuration.php',
                          '/openid-configuration.php', '/openid-configuration']:
                if path.endswith(suffix):
                    path = path[:-len(suffix)]
                    break
            extracted_base = f"{parsed.scheme}://{parsed.netloc}{path}".rstrip('/')
            if extracted_base != base_url:
                log.info(f"Extracted base URL: {extracted_base}")
                discovery_urls.append(f"{extracted_base}/.well-known/openid-configuration")
                discovery_urls.append(f"{extracted_base}/oauth/openid-configuration.php")
        else:
            # Standard discovery paths
            discovery_urls.append(f"{base_url}/.well-known/openid-configuration")
            discovery_urls.append(f"{base_url}/oauth/openid-configuration.php")

        last_error = None
        for discovery_url in discovery_urls:
            log.info(f"Trying OIDC discovery at {discovery_url}")

            try:
                response = requests.get(discovery_url, timeout=10, verify=True)
                if response.status_code == 200:
                    try:
                        config_data = response.json()

                        # Update endpoints from discovery
                        self.authorization_endpoint = config_data.get('authorization_endpoint')
                        self.token_endpoint = config_data.get('token_endpoint')
                        self.userinfo_endpoint = config_data.get('userinfo_endpoint')
                        self.jwks_uri = config_data.get('jwks_uri')
                        self.end_session_endpoint = config_data.get('end_session_endpoint')
                        self.last_discovery_at = datetime.now(timezone.utc)

                        # Update scopes based on what provider supports
                        scopes_supported = config_data.get('scopes_supported', [])
                        if scopes_supported:
                            # Filter our desired scopes to only include supported ones
                            desired_scopes = ['openid', 'profile', 'email', 'roles']
                            self.scopes = [s for s in desired_scopes if s in scopes_supported]
                            # Ensure 'openid' is always first and present
                            if 'openid' not in self.scopes and 'openid' in scopes_supported:
                                self.scopes.insert(0, 'openid')
                            log.info(f"Scopes set to supported: {self.scopes}")

                        log.info(f"OIDC endpoints discovered successfully from {discovery_url}")
                        return True, "OIDC configuration discovered successfully"
                    except ValueError:
                        log.debug(f"Response from {discovery_url} is not valid JSON")
                        continue
                else:
                    log.debug(f"Discovery at {discovery_url} returned {response.status_code}")

            except requests.exceptions.RequestException as e:
                last_error = str(e)
                log.debug(f"Discovery at {discovery_url} failed: {e}")
                continue

        error_msg = f"No OIDC configuration found at any discovery path. Last error: {last_error}" if last_error else "No OIDC configuration found at any discovery path"
        log.error(error_msg)
        return False, error_msg

    def save(self):
        """
        Save configuration to database

        Returns:
            tuple: (success: bool, message: str)
        """
        try:
            # Get or create config record
            db_config = ub.session.query(OIDCConfigModel).filter_by(
                provider_name=self.provider_name
            ).first()

            if not db_config:
                db_config = OIDCConfigModel()
                db_config.provider_name = self.provider_name

            # Update fields
            db_config.enabled = self.enabled
            db_config.issuer_url = self.issuer_url
            db_config.authorization_endpoint = self.authorization_endpoint
            db_config.token_endpoint = self.token_endpoint
            db_config.userinfo_endpoint = self.userinfo_endpoint
            db_config.jwks_uri = self.jwks_uri
            db_config.end_session_endpoint = self.end_session_endpoint
            db_config.client_id = self.client_id
            db_config.client_secret_encrypted = self._encrypt_secret(self.client_secret)
            db_config.redirect_uri = self.redirect_uri
            db_config.post_logout_redirect_uri = self.post_logout_redirect_uri
            db_config.scopes = ' '.join(self.scopes)
            db_config.auto_provision_users = self.auto_provision_users
            db_config.update_user_on_login = self.update_user_on_login
            db_config.username_claim = self.username_claim
            db_config.email_claim = self.email_claim
            db_config.name_claim = self.name_claim
            db_config.roles_claim = self.roles_claim
            db_config.role_mapping_json = self.role_mapping
            db_config.default_role = self.default_role
            db_config.products_claim = self.products_claim
            db_config.enable_product_mapping = self.enable_product_mapping
            db_config.product_permission_mode = self.product_permission_mode
            db_config.fallback_to_role_mapping = self.fallback_to_role_mapping
            db_config.require_https = self.require_https
            db_config.token_endpoint_auth_method = self.token_endpoint_auth_method
            db_config.webhook_secret_encrypted = self._encrypt_secret(self.webhook_secret) if self.webhook_secret else None
            db_config.webhook_enabled = self.webhook_enabled
            db_config.last_discovery_at = self.last_discovery_at
            db_config.updated_at = datetime.now(timezone.utc)

            if not self.id:
                ub.session.add(db_config)

            ub.session.commit()
            self.id = db_config.id

            log.info(f"OIDC configuration saved successfully for provider {self.provider_name}")
            return True, "Configuration saved successfully"

        except Exception as e:
            ub.session.rollback()
            log.error(f"Failed to save OIDC configuration: {e}")
            return False, f"Failed to save configuration: {str(e)}"

    def validate(self):
        """
        Validate configuration

        Returns:
            tuple: (valid: bool, errors: list)
        """
        errors = []

        if not self.issuer_url:
            errors.append("Issuer URL is required")

        if not self.client_id:
            errors.append("Client ID is required")

        if not self.client_secret:
            errors.append("Client Secret is required")

        if not self.redirect_uri:
            errors.append("Redirect URI is required")

        if self.require_https:
            if self.issuer_url and not self.issuer_url.startswith('https://'):
                errors.append("Issuer URL must use HTTPS")
            if self.redirect_uri and not self.redirect_uri.startswith('https://'):
                errors.append("Redirect URI must use HTTPS")
            # Validate all discovered endpoints use HTTPS
            for name, endpoint in [
                ('Authorization endpoint', self.authorization_endpoint),
                ('Token endpoint', self.token_endpoint),
                ('UserInfo endpoint', self.userinfo_endpoint),
                ('JWKS URI', self.jwks_uri),
                ('End session endpoint', self.end_session_endpoint)
            ]:
                if endpoint and not endpoint.startswith('https://'):
                    errors.append(f"{name} must use HTTPS: {endpoint}")

        if not self.authorization_endpoint or not self.token_endpoint:
            errors.append("OIDC endpoints not discovered. Click 'Discover Configuration' button.")

        return len(errors) == 0, errors


def get_oidc_config(provider_name='WHMCS'):
    """
    Get OIDC configuration from database

    Args:
        provider_name: Name of the OIDC provider

    Returns:
        OIDCConfig instance or None
    """
    try:
        db_config = ub.session.query(OIDCConfigModel).filter_by(
            provider_name=provider_name
        ).first()

        if db_config:
            return OIDCConfig(db_config)
        else:
            # Debug level since this is normal when OIDC is not configured
            log.debug(f"No OIDC configuration found for provider {provider_name}")
            return None

    except Exception as e:
        log.error(f"Failed to load OIDC configuration: {e}")
        return None


def is_oidc_enabled():
    """
    Check if OIDC authentication is enabled

    Returns:
        bool
    """
    try:
        oidc_config = get_oidc_config()
        return oidc_config is not None and oidc_config.enabled
    except Exception:
        # OIDC tables might not exist yet, return False
        return False
