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
OIDC Client Implementation
Handles OAuth/OIDC flows with PKCE support
"""

import secrets
import hashlib
import base64
import requests
from datetime import datetime, timezone, timedelta
from authlib.jose import jwt, JsonWebKey
from authlib.jose.errors import JoseError
from .. import logger

log = logger.create()


class OIDCClient:
    """OIDC Client for authentication with WHMCS"""

    def __init__(self, oidc_config):
        """
        Initialize OIDC client

        Args:
            oidc_config: OIDCConfig instance
        """
        self.config = oidc_config
        self._jwks = None
        self._jwks_fetched_at = None

    def generate_pkce_pair(self):
        """
        Generate PKCE code_verifier and code_challenge

        Returns:
            tuple: (code_verifier, code_challenge)
        """
        # Generate code_verifier (43-128 characters)
        code_verifier = base64.urlsafe_b64encode(
            secrets.token_bytes(32)
        ).decode('utf-8').rstrip('=')

        # Generate code_challenge using S256 method
        code_challenge = base64.urlsafe_b64encode(
            hashlib.sha256(code_verifier.encode('utf-8')).digest()
        ).decode('utf-8').rstrip('=')

        return code_verifier, code_challenge

    def generate_state(self):
        """
        Generate cryptographically secure state parameter

        Returns:
            str: Random state string
        """
        return secrets.token_urlsafe(32)

    def generate_nonce(self):
        """
        Generate nonce for ID token validation

        Returns:
            str: Random nonce string
        """
        return secrets.token_urlsafe(32)

    def get_authorization_url(self, state, code_challenge, nonce=None, redirect_after=None):
        """
        Build authorization URL for OIDC flow

        Args:
            state: CSRF protection state parameter
            code_challenge: PKCE code challenge
            nonce: Nonce for ID token validation
            redirect_after: URL to redirect to after login

        Returns:
            str: Authorization URL
        """
        # Nonce is required for replay attack protection (OIDC Core 3.1.3.7)
        if not nonce:
            raise ValueError("Nonce is required for OIDC authorization request")

        params = {
            'client_id': self.config.client_id,
            'redirect_uri': self.config.redirect_uri,
            'response_type': 'code',
            'scope': ' '.join(self.config.scopes),
            'state': state,
            'code_challenge': code_challenge,
            'code_challenge_method': 'S256',
            'nonce': nonce  # Required for ID token validation
        }

        # Build query string
        query_string = '&'.join([f"{k}={requests.utils.quote(str(v))}" for k, v in params.items()])
        return f"{self.config.authorization_endpoint}?{query_string}"

    def exchange_code_for_tokens(self, code, code_verifier):
        """
        Exchange authorization code for tokens

        Args:
            code: Authorization code
            code_verifier: PKCE code verifier

        Returns:
            dict: Token response or None
        """
        try:
            data = {
                'grant_type': 'authorization_code',
                'code': code,
                'redirect_uri': self.config.redirect_uri,
                'client_id': self.config.client_id,
                'client_secret': self.config.client_secret,
                'code_verifier': code_verifier
            }

            response = requests.post(
                self.config.token_endpoint,
                data=data,
                headers={'Content-Type': 'application/x-www-form-urlencoded'},
                timeout=30,
                verify=True  # Enforce SSL certificate verification
            )

            if response.status_code != 200:
                log.error(f"Token exchange failed: {response.status_code} - {response.text}")
                return None

            return response.json()

        except Exception as e:
            log.error(f"Error exchanging code for tokens: {e}")
            return None

    def fetch_userinfo(self, access_token):
        """
        Fetch user information from UserInfo endpoint

        Args:
            access_token: Access token

        Returns:
            dict: User information or None
        """
        try:
            headers = {
                'Authorization': f'Bearer {access_token}'
            }

            response = requests.get(
                self.config.userinfo_endpoint,
                headers=headers,
                timeout=30,
                verify=True  # Enforce SSL certificate verification
            )

            if response.status_code != 200:
                log.error(f"UserInfo request failed: {response.status_code} - {response.text}")
                return None

            return response.json()

        except Exception as e:
            log.error(f"Error fetching userinfo: {e}")
            return None

    def _fetch_jwks(self):
        """
        Fetch JSON Web Key Set from provider

        Returns:
            dict: JWKS or None
        """
        try:
            # Cache JWKS for 1 hour
            if self._jwks and self._jwks_fetched_at:
                age = (datetime.now(timezone.utc) - self._jwks_fetched_at).total_seconds()
                if age < 3600:  # 1 hour
                    return self._jwks

            response = requests.get(self.config.jwks_uri, timeout=10, verify=True)
            if response.status_code == 200:
                self._jwks = response.json()
                self._jwks_fetched_at = datetime.now(timezone.utc)
                return self._jwks

            log.error(f"Failed to fetch JWKS: {response.status_code}")
            return None

        except Exception as e:
            log.error(f"Error fetching JWKS: {e}")
            return None

    def validate_id_token(self, id_token, nonce=None):
        """
        Validate ID token (JWT)

        Args:
            id_token: ID token string
            nonce: Expected nonce value

        Returns:
            dict: Validated claims or None
        """
        try:
            # Fetch JWKS
            jwks_data = self._fetch_jwks()
            if not jwks_data:
                log.error("Cannot validate ID token: JWKS not available")
                return None

            # Create JsonWebKey from JWKS
            jwks = JsonWebKey.import_key_set(jwks_data)

            # Nonce is required for replay attack protection (OIDC Core 3.1.3.7)
            if not nonce:
                log.error("Nonce is required for ID token validation")
                return None

            # Decode and validate ID token
            claims_options = {
                'iss': {'essential': True, 'value': self.config.issuer_url},
                'aud': {'essential': True, 'value': self.config.client_id},
                'exp': {'essential': True},
                'iat': {'essential': True},
                'nonce': {'essential': True, 'value': nonce}  # Required
            }

            claims = jwt.decode(
                id_token,
                jwks,
                claims_options=claims_options
            )

            log.info("ID token validated successfully")
            return claims

        except JoseError as e:
            log.error(f"ID token validation failed: {e}")
            return None
        except Exception as e:
            log.error(f"Error validating ID token: {e}")
            return None

    def refresh_token(self, refresh_token):
        """
        Refresh access token using refresh token

        Args:
            refresh_token: Refresh token

        Returns:
            dict: New token response or None
        """
        try:
            data = {
                'grant_type': 'refresh_token',
                'refresh_token': refresh_token,
                'client_id': self.config.client_id,
                'client_secret': self.config.client_secret
            }

            response = requests.post(
                self.config.token_endpoint,
                data=data,
                headers={'Content-Type': 'application/x-www-form-urlencoded'},
                timeout=30,
                verify=True  # Enforce SSL certificate verification
            )

            if response.status_code != 200:
                log.error(f"Token refresh failed: {response.status_code} - {response.text}")
                return None

            return response.json()

        except Exception as e:
            log.error(f"Error refreshing token: {e}")
            return None

    def get_end_session_url(self, id_token_hint=None, post_logout_redirect_uri=None):
        """
        Build end session URL for logout

        Args:
            id_token_hint: ID token hint
            post_logout_redirect_uri: Post-logout redirect URI

        Returns:
            str: End session URL or None
        """
        if not self.config.end_session_endpoint:
            return None

        params = {}

        if id_token_hint:
            params['id_token_hint'] = id_token_hint

        if post_logout_redirect_uri or self.config.post_logout_redirect_uri:
            params['post_logout_redirect_uri'] = post_logout_redirect_uri or self.config.post_logout_redirect_uri

        if not params:
            return self.config.end_session_endpoint

        query_string = '&'.join([f"{k}={requests.utils.quote(str(v))}" for k, v in params.items()])
        return f"{self.config.end_session_endpoint}?{query_string}"
