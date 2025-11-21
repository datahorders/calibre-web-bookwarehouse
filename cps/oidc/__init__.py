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
OIDC (OpenID Connect) Module for Calibre-Web

This module provides OIDC authentication integration with WHMCS as the identity provider.
It supports:
- OIDC Authorization Code Flow with PKCE
- Automatic user provisioning from WHMCS
- Role mapping from WHMCS to Calibre-Web
- Token management (encryption, refresh)
- Webhook handling for user sync
"""

from . import models
from .config import OIDCConfig, get_oidc_config
from .client import OIDCClient

__all__ = [
    'models',
    'OIDCConfig',
    'get_oidc_config',
    'OIDCClient',
]
