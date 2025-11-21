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
Role Mapping for OIDC
Maps WHMCS roles to Calibre-Web roles
"""

from .. import constants, logger

log = logger.create()


def map_roles_to_calibre(oidc_roles, role_mapping, default_role=constants.ROLE_USER):
    """
    Map WHMCS/OIDC roles to Calibre-Web roles

    Args:
        oidc_roles: List of role strings from OIDC provider
        role_mapping: Dictionary mapping OIDC roles to Calibre-Web role integers
        default_role: Default role if no mapping found

    Returns:
        int: Calibre-Web role (bit-flag value)

    Example:
        role_mapping = {
            "admin": ROLE_ADMIN | ROLE_DOWNLOAD | ROLE_UPLOAD | ROLE_EDIT,
            "user": ROLE_DOWNLOAD | ROLE_VIEWER,
            "guest": ROLE_VIEWER
        }
    """
    if not oidc_roles:
        log.debug("No OIDC roles provided, using default role")
        return default_role

    calibre_role = 0

    # Ensure oidc_roles is a list
    if isinstance(oidc_roles, str):
        oidc_roles = [oidc_roles]

    for oidc_role in oidc_roles:
        if oidc_role in role_mapping:
            # Use OR operation to combine multiple roles
            calibre_role |= int(role_mapping[oidc_role])
            log.debug(f"Mapped OIDC role '{oidc_role}' to Calibre role {role_mapping[oidc_role]}")
        else:
            log.debug(f"No mapping found for OIDC role '{oidc_role}'")

    # If no roles were mapped, use default
    if calibre_role == 0:
        log.info(f"No OIDC roles mapped, using default role {default_role}")
        calibre_role = default_role

    return calibre_role


def get_default_role_mapping():
    """
    Get default role mapping configuration

    Returns:
        dict: Default role mapping
    """
    return {
        "admin": (constants.ROLE_ADMIN | constants.ROLE_DOWNLOAD | constants.ROLE_UPLOAD |
                  constants.ROLE_EDIT | constants.ROLE_DELETE_BOOKS | constants.ROLE_VIEWER |
                  constants.ROLE_EDIT_SHELFS | constants.ROLE_PASSWD),
        "user": (constants.ROLE_DOWNLOAD | constants.ROLE_VIEWER | constants.ROLE_PASSWD |
                 constants.ROLE_EDIT_SHELFS),
        "guest": constants.ROLE_VIEWER
    }


def role_to_string(role_value):
    """
    Convert role bit-flag value to human-readable string

    Args:
        role_value: Role bit-flag integer

    Returns:
        list: List of role names
    """
    roles = []

    if role_value & constants.ROLE_ADMIN:
        roles.append("Admin")
    if role_value & constants.ROLE_DOWNLOAD:
        roles.append("Download")
    if role_value & constants.ROLE_UPLOAD:
        roles.append("Upload")
    if role_value & constants.ROLE_EDIT:
        roles.append("Edit Metadata")
    if role_value & constants.ROLE_DELETE_BOOKS:
        roles.append("Delete Books")
    if role_value & constants.ROLE_VIEWER:
        roles.append("Viewer")
    if role_value & constants.ROLE_EDIT_SHELFS:
        roles.append("Edit Shelves")
    if role_value & constants.ROLE_PASSWD:
        roles.append("Change Password")

    return roles if roles else ["User"]
