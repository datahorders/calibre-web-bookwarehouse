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
Database migration script for OIDC tables and columns
"""

from sqlalchemy import text
from .. import logger
from .models import OIDCConfig, OIDCUserMapping, OIDCTokens, OIDCSession, OIDCAuditLog

log = logger.create()


def upgrade_database(session):
    """
    Add OIDC tables and columns to the database

    Args:
        session: SQLAlchemy session

    Returns:
        tuple: (success: bool, message: str)
    """
    try:
        log.info("Starting OIDC database migration...")

        # Create new OIDC tables
        log.info("Creating OIDC tables...")
        OIDCConfig.__table__.create(bind=session.bind, checkfirst=True)
        OIDCUserMapping.__table__.create(bind=session.bind, checkfirst=True)
        OIDCTokens.__table__.create(bind=session.bind, checkfirst=True)
        OIDCSession.__table__.create(bind=session.bind, checkfirst=True)
        OIDCAuditLog.__table__.create(bind=session.bind, checkfirst=True)
        log.info("OIDC tables created successfully")

        # Add columns to existing user table
        log.info("Adding OIDC columns to user table...")
        try:
            with session.bind.connect() as conn:
                # Check if columns already exist
                result = conn.execute(text("PRAGMA table_info(user)"))
                existing_columns = [row[1] for row in result]

                if 'oidc_enabled' not in existing_columns:
                    conn.execute(text("ALTER TABLE user ADD COLUMN oidc_enabled BOOLEAN DEFAULT 0"))
                    conn.commit()
                    log.info("Added oidc_enabled column")

                if 'oidc_subject' not in existing_columns:
                    conn.execute(text("ALTER TABLE user ADD COLUMN oidc_subject VARCHAR(256)"))
                    conn.commit()
                    log.info("Added oidc_subject column")

                if 'last_oidc_sync' not in existing_columns:
                    conn.execute(text("ALTER TABLE user ADD COLUMN last_oidc_sync DATETIME"))
                    conn.commit()
                    log.info("Added last_oidc_sync column")

                if 'account_source' not in existing_columns:
                    conn.execute(text("ALTER TABLE user ADD COLUMN account_source VARCHAR(32) DEFAULT 'local'"))
                    conn.commit()
                    log.info("Added account_source column")

                # Create indexes
                try:
                    conn.execute(text("CREATE INDEX IF NOT EXISTS idx_user_oidc_subject ON user(oidc_subject)"))
                    conn.execute(text("CREATE INDEX IF NOT EXISTS idx_user_account_source ON user(account_source)"))
                    conn.commit()
                    log.info("Created indexes on user table")
                except Exception as idx_error:
                    log.warning(f"Index creation warning (may already exist): {idx_error}")

        except Exception as col_error:
            log.error(f"Error adding columns to user table: {col_error}")
            return False, f"Failed to add columns to user table: {str(col_error)}"

        log.info("OIDC database migration completed successfully")
        return True, "OIDC database migration completed successfully"

    except Exception as e:
        log.error(f"OIDC database migration failed: {e}")
        import traceback
        log.error(traceback.format_exc())
        return False, f"OIDC database migration failed: {str(e)}"


def downgrade_database(session):
    """
    Remove OIDC tables and columns from the database

    Args:
        session: SQLAlchemy session

    Returns:
        tuple: (success: bool, message: str)
    """
    try:
        log.info("Starting OIDC database downgrade...")

        # Drop OIDC tables
        log.info("Dropping OIDC tables...")
        OIDCAuditLog.__table__.drop(bind=session.bind, checkfirst=True)
        OIDCSession.__table__.drop(bind=session.bind, checkfirst=True)
        OIDCTokens.__table__.drop(bind=session.bind, checkfirst=True)
        OIDCUserMapping.__table__.drop(bind=session.bind, checkfirst=True)
        OIDCConfig.__table__.drop(bind=session.bind, checkfirst=True)
        log.info("OIDC tables dropped successfully")

        # Note: SQLite doesn't support dropping columns, so we leave them in place
        log.warning("Note: SQLite doesn't support dropping columns. OIDC columns remain in user table but are inactive.")

        log.info("OIDC database downgrade completed")
        return True, "OIDC database downgrade completed (note: columns remain in user table)"

    except Exception as e:
        log.error(f"OIDC database downgrade failed: {e}")
        return False, f"OIDC database downgrade failed: {str(e)}"


def check_migration_status(session):
    """
    Check if OIDC migration has been applied

    Args:
        session: SQLAlchemy session

    Returns:
        bool: True if migration is applied, False otherwise
    """
    try:
        # Check if oidc_config table exists
        result = session.execute(text("SELECT name FROM sqlite_master WHERE type='table' AND name='oidc_config'"))
        return result.fetchone() is not None
    except Exception as e:
        log.error(f"Error checking migration status: {e}")
        return False
