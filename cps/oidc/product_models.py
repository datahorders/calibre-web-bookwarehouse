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
Product Mapping Models for OIDC
Maps WHMCS products to Calibre-Web permissions
"""

from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text
from .. import ub


class OIDCProductMapping(ub.Base):
    """Maps WHMCS product IDs to Calibre-Web roles"""

    __tablename__ = 'oidc_product_mapping'

    id = Column(Integer, primary_key=True)
    provider_name = Column(String(64), nullable=False, default='WHMCS')

    # Product Configuration
    product_id = Column(String(64), nullable=False)
    product_name = Column(String(256))
    product_description = Column(Text)

    # Permission Mapping
    calibre_role = Column(Integer, nullable=False, default=0)
    priority = Column(Integer, default=0)

    # Product Rules
    require_active = Column(Boolean, default=True)
    check_expiry = Column(Boolean, default=True)

    # Metadata
    created_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    def __repr__(self):
        return f'<OIDCProductMapping {self.provider_name}:{self.product_id}>'

    def to_dict(self):
        """Convert to dictionary for JSON serialization"""
        return {
            'id': self.id,
            'provider_name': self.provider_name,
            'product_id': self.product_id,
            'product_name': self.product_name,
            'product_description': self.product_description,
            'calibre_role': self.calibre_role,
            'priority': self.priority,
            'require_active': self.require_active,
            'check_expiry': self.check_expiry,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }
