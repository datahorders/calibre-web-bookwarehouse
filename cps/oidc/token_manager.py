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
Token Management for OIDC
Handles token storage, encryption, and refresh
"""

from datetime import datetime, timezone, timedelta
from cryptography.fernet import Fernet
from .. import ub, config, logger
from .models import OIDCTokens

log = logger.create()


class TokenManager:
    """Manages OIDC tokens with encryption"""

    @staticmethod
    def _get_encryption_key():
        """Get encryption key for tokens using PBKDF2 key derivation"""
        from base64 import urlsafe_b64encode
        from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
        from cryptography.hazmat.primitives import hashes
        import uuid

        secret = config.config_calibre_uuid
        if not secret:
            # Auto-generate UUID for API-only installations (no Calibre library)
            secret = str(uuid.uuid4())
            config.config_calibre_uuid = secret
            try:
                ub.session.commit()
                log.info("Generated new UUID for token encryption")
            except Exception as e:
                log.warning(f"Could not persist generated UUID: {e}")

        # Use PBKDF2 with static salt for deterministic key derivation
        # Salt is static because we need to derive the same key on each call
        salt = b'calibre_web_oidc_tokens_v1'
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
        )
        key = urlsafe_b64encode(kdf.derive(secret.encode()))
        return key

    @staticmethod
    def _encrypt_token(token):
        """Encrypt a token"""
        if not token:
            return None
        f = Fernet(TokenManager._get_encryption_key())
        return f.encrypt(token.encode()).decode()

    @staticmethod
    def _decrypt_token(encrypted_token):
        """Decrypt a token"""
        if not encrypted_token:
            return None
        try:
            f = Fernet(TokenManager._get_encryption_key())
            return f.decrypt(encrypted_token.encode()).decode()
        except Exception as e:
            log.error(f"Failed to decrypt token: {e}")
            return None

    @staticmethod
    def store_tokens(user_id, access_token, refresh_token=None, id_token=None,
                     expires_in=None, scope=None, provider_name='WHMCS'):
        """
        Store OIDC tokens for a user

        Args:
            user_id: User ID
            access_token: Access token
            refresh_token: Refresh token (optional)
            id_token: ID token (optional)
            expires_in: Token expiration in seconds
            scope: Token scope
            provider_name: Provider name

        Returns:
            bool: Success status
        """
        try:
            # Get or create token record
            token_record = ub.session.query(OIDCTokens).filter_by(
                user_id=user_id,
                provider_name=provider_name
            ).first()

            if not token_record:
                token_record = OIDCTokens()
                token_record.user_id = user_id
                token_record.provider_name = provider_name

            # Encrypt and store tokens
            token_record.access_token_encrypted = TokenManager._encrypt_token(access_token)
            token_record.refresh_token_encrypted = TokenManager._encrypt_token(refresh_token) if refresh_token else None
            token_record.id_token_encrypted = TokenManager._encrypt_token(id_token) if id_token else None

            # Set metadata
            token_record.token_type = 'Bearer'
            token_record.issued_at = datetime.now(timezone.utc)
            if expires_in:
                token_record.expires_at = datetime.now(timezone.utc) + timedelta(seconds=expires_in)
            token_record.scope = scope
            token_record.updated_at = datetime.now(timezone.utc)

            if token_record.id is None:
                ub.session.add(token_record)

            ub.session.commit()
            log.info(f"Tokens stored successfully for user {user_id}")
            return True

        except Exception as e:
            ub.session.rollback()
            log.error(f"Failed to store tokens for user {user_id}: {e}")
            return False

    @staticmethod
    def get_tokens(user_id, provider_name='WHMCS'):
        """
        Retrieve tokens for a user

        Args:
            user_id: User ID
            provider_name: Provider name

        Returns:
            dict: Token data or None
        """
        try:
            token_record = ub.session.query(OIDCTokens).filter_by(
                user_id=user_id,
                provider_name=provider_name
            ).first()

            if not token_record:
                return None

            return {
                'access_token': TokenManager._decrypt_token(token_record.access_token_encrypted),
                'refresh_token': TokenManager._decrypt_token(token_record.refresh_token_encrypted),
                'id_token': TokenManager._decrypt_token(token_record.id_token_encrypted),
                'token_type': token_record.token_type,
                'expires_at': token_record.expires_at,
                'scope': token_record.scope,
                'issued_at': token_record.issued_at
            }

        except Exception as e:
            log.error(f"Failed to retrieve tokens for user {user_id}: {e}")
            return None

    @staticmethod
    def is_token_expired(user_id, provider_name='WHMCS'):
        """
        Check if access token is expired

        Args:
            user_id: User ID
            provider_name: Provider name

        Returns:
            bool: True if expired, False otherwise
        """
        try:
            token_record = ub.session.query(OIDCTokens).filter_by(
                user_id=user_id,
                provider_name=provider_name
            ).first()

            if not token_record or not token_record.expires_at:
                return True

            return datetime.now(timezone.utc) >= token_record.expires_at

        except Exception as e:
            log.error(f"Failed to check token expiration for user {user_id}: {e}")
            return True

    @staticmethod
    def delete_tokens(user_id, provider_name='WHMCS'):
        """
        Delete tokens for a user

        Args:
            user_id: User ID
            provider_name: Provider name

        Returns:
            bool: Success status
        """
        try:
            token_record = ub.session.query(OIDCTokens).filter_by(
                user_id=user_id,
                provider_name=provider_name
            ).first()

            if token_record:
                ub.session.delete(token_record)
                ub.session.commit()
                log.info(f"Tokens deleted for user {user_id}")

            return True

        except Exception as e:
            ub.session.rollback()
            log.error(f"Failed to delete tokens for user {user_id}: {e}")
            return False

    @staticmethod
    def refresh_access_token(user_id, oidc_client, provider_name='WHMCS'):
        """
        Refresh access token using refresh token

        Args:
            user_id: User ID
            oidc_client: OIDCClient instance
            provider_name: Provider name

        Returns:
            tuple: (success: bool, new_access_token: str or None)
        """
        try:
            tokens = TokenManager.get_tokens(user_id, provider_name)
            if not tokens or not tokens['refresh_token']:
                log.warning(f"No refresh token available for user {user_id}")
                return False, None

            # Request new tokens using refresh token
            new_tokens = oidc_client.refresh_token(tokens['refresh_token'])
            if not new_tokens:
                log.error(f"Failed to refresh token for user {user_id}")
                return False, None

            # Store new tokens
            TokenManager.store_tokens(
                user_id=user_id,
                access_token=new_tokens.get('access_token'),
                refresh_token=new_tokens.get('refresh_token', tokens['refresh_token']),
                id_token=new_tokens.get('id_token'),
                expires_in=new_tokens.get('expires_in'),
                scope=new_tokens.get('scope'),
                provider_name=provider_name
            )

            log.info(f"Access token refreshed successfully for user {user_id}")
            return True, new_tokens.get('access_token')

        except Exception as e:
            log.error(f"Failed to refresh token for user {user_id}: {e}")
            return False, None
