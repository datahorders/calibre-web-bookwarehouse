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
Database models for OIDC authentication
"""

from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, ForeignKey, JSON
from sqlalchemy.orm import relationship
from .. import ub


class OIDCConfig(ub.Base):
    """OIDC Provider Configuration"""

    __tablename__ = 'oidc_config'

    id = Column(Integer, primary_key=True)
    provider_name = Column(String(64), nullable=False, default='WHMCS', unique=True)
    enabled = Column(Boolean, nullable=False, default=False)

    # OIDC Discovery
    issuer_url = Column(String(512), nullable=False)
    authorization_endpoint = Column(String(512))
    token_endpoint = Column(String(512))
    userinfo_endpoint = Column(String(512))
    jwks_uri = Column(String(512))
    end_session_endpoint = Column(String(512))

    # Client Configuration
    client_id = Column(String(256), nullable=False)
    client_secret_encrypted = Column(String(512), nullable=False)
    redirect_uri = Column(String(512), nullable=False)
    post_logout_redirect_uri = Column(String(512))

    # Scopes and Claims
    scopes = Column(String(512), default='openid profile email roles')

    # User Provisioning Settings
    auto_provision_users = Column(Boolean, default=True)
    update_user_on_login = Column(Boolean, default=True)
    username_claim = Column(String(64), default='preferred_username')
    email_claim = Column(String(64), default='email')
    name_claim = Column(String(64), default='name')
    roles_claim = Column(String(64), default='roles')

    # Role Mapping Configuration (JSON: {"whmcs_role": calibre_role_int})
    role_mapping_json = Column(JSON)
    default_role = Column(Integer, default=0)  # Default calibre-web role

    # Product-Based Access Control Configuration
    products_claim = Column(String(64), default='products')  # Name of products claim in userinfo
    enable_product_mapping = Column(Boolean, default=False)  # Enable product-based access control
    product_permission_mode = Column(String(32), default='replace')  # replace, combine, products_only
    fallback_to_role_mapping = Column(Boolean, default=True)  # Use role mapping if no products

    # Security Settings
    require_https = Column(Boolean, default=True)
    token_endpoint_auth_method = Column(String(32), default='client_secret_post')

    # Webhook Configuration
    webhook_secret_encrypted = Column(String(512))
    webhook_enabled = Column(Boolean, default=False)

    # Metadata
    created_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    last_discovery_at = Column(DateTime)

    def __repr__(self):
        return f'<OIDCConfig {self.provider_name}>'


class OIDCUserMapping(ub.Base):
    """Maps OIDC subject identifiers to Calibre-Web users"""

    __tablename__ = 'oidc_user_mapping'

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('user.id', ondelete='CASCADE'), nullable=False)
    provider_name = Column(String(64), nullable=False, default='WHMCS')

    # OIDC Identity
    subject = Column(String(256), nullable=False)  # 'sub' claim from OIDC
    provider_user_id = Column(String(256))  # WHMCS user ID

    # User Claims (cached from last login)
    email = Column(String(256))
    username = Column(String(256))
    display_name = Column(String(256))

    # Product-Based Access Control (cached from last login)
    active_products = Column(Text)  # JSON array of active product IDs with metadata
    product_permissions = Column(Integer)  # Calculated role from products (cached)
    last_product_sync = Column(DateTime)  # Timestamp of last product synchronization

    # Metadata
    first_login_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    last_login_at = Column(DateTime)
    login_count = Column(Integer, default=1)

    # Link Status
    link_status = Column(String(32), default='active')  # active, suspended, deleted

    # Relationships
    user = relationship('User')

    def __repr__(self):
        return f'<OIDCUserMapping user_id={self.user_id} subject={self.subject}>'


class OIDCTokens(ub.Base):
    """Stores OIDC tokens (encrypted) for token refresh"""

    __tablename__ = 'oidc_tokens'

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('user.id', ondelete='CASCADE'), nullable=False)
    provider_name = Column(String(64), nullable=False, default='WHMCS')

    # Tokens (Fernet encrypted)
    access_token_encrypted = Column(Text)
    refresh_token_encrypted = Column(Text)
    id_token_encrypted = Column(Text)

    # Token Metadata
    token_type = Column(String(32), default='Bearer')
    expires_at = Column(DateTime)
    issued_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    scope = Column(String(512))

    # Metadata
    created_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    # Relationships
    user = relationship('User')

    def __repr__(self):
        return f'<OIDCTokens user_id={self.user_id}>'


class OIDCSession(ub.Base):
    """Tracks OIDC authentication sessions with state parameter"""

    __tablename__ = 'oidc_sessions'

    id = Column(Integer, primary_key=True)
    session_id = Column(String(64), nullable=False, unique=True)

    # PKCE Parameters
    state = Column(String(64), nullable=False, unique=True)  # CSRF protection
    nonce = Column(String(64))  # Replay attack protection
    code_verifier = Column(String(128), nullable=False)  # PKCE code verifier
    code_challenge = Column(String(64), nullable=False)  # PKCE code challenge

    # Metadata
    created_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    expires_at = Column(DateTime, nullable=False)
    used = Column(Boolean, default=False)
    redirect_after_login = Column(String(512))  # Original URL user tried to access

    def __repr__(self):
        return f'<OIDCSession state={self.state}>'


class OIDCAuditLog(ub.Base):
    """Audit trail for OIDC authentication events"""

    __tablename__ = 'oidc_audit_log'

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('user.id', ondelete='SET NULL'))
    event_type = Column(String(64), nullable=False)  # login, logout, provision, update, error
    provider_name = Column(String(64), default='WHMCS')

    # Event Details
    success = Column(Boolean, nullable=False)
    error_message = Column(Text)
    ip_address = Column(String(45))
    user_agent = Column(String(512))

    # Additional Context
    metadata_json = Column(JSON)  # Additional event-specific data

    # Timestamp
    created_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    # Relationships
    user = relationship('User')

    def __repr__(self):
        return f'<OIDCAuditLog {self.event_type} user_id={self.user_id}>'
