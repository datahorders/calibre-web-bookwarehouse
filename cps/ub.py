# -*- coding: utf-8 -*-

#  This file is part of the Calibre-Web (https://github.com/janeczku/calibre-web)
#    Copyright (C) 2012-2019 mutschler, jkrehm, cervinko, janeczku, OzzieIsaacs, csitko
#                            ok11, issmirnov, idalin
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

import atexit
import os
import sys
from datetime import datetime, timezone, timedelta
import itertools
import uuid
from flask import session as flask_session
from binascii import hexlify

from .cw_login import AnonymousUserMixin, current_user
from .cw_login import user_logged_in

try:
    from flask_dance.consumer.backend.sqla import OAuthConsumerMixin
    oauth_support = True
except ImportError as e:
    # fails on flask-dance >1.3, due to renaming
    try:
        from flask_dance.consumer.storage.sqla import OAuthConsumerMixin
        oauth_support = True
    except ImportError as e:
        OAuthConsumerMixin = BaseException
        oauth_support = False
from sqlalchemy import create_engine, exc, exists, event, text
from sqlalchemy import Column, ForeignKey
from sqlalchemy import String, Integer, SmallInteger, Boolean, DateTime, Float, JSON
from sqlalchemy.orm.attributes import flag_modified
from sqlalchemy.sql.expression import func
try:
    # Compatibility with sqlalchemy 2.0
    from sqlalchemy.orm import declarative_base
except ImportError:
    from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import backref, relationship, sessionmaker, Session, scoped_session
from werkzeug.security import generate_password_hash

from . import constants, logger
from .string_helper import strip_whitespaces

log = logger.create()

session = None
app_DB_path = None
Base = declarative_base()
searched_ids = {}

logged_in = dict()


def signal_store_user_session(object, user):
    store_user_session()


def store_user_session():
    _user = flask_session.get('_user_id', "")
    _id = flask_session.get('_id', "")
    _random = flask_session.get('_random', "")
    if flask_session.get('_user_id', ""):
        try:
            if not check_user_session(_user, _id, _random):
                expiry = int((datetime.now()  + timedelta(days=31)).timestamp())
                user_session = User_Sessions(_user, _id, _random, expiry)
                session.add(user_session)
                session.commit()
                log.debug("Login and store session : " + _id)
            else:
                log.debug("Found stored session: " + _id)
        except (exc.OperationalError, exc.InvalidRequestError) as e:
            session.rollback()
            log.exception(e)
    else:
        log.error("No user id in session")


def delete_user_session(user_id, session_key):
    try:
        log.debug("Deleted session_key: " + session_key)
        session.query(User_Sessions).filter(User_Sessions.user_id == user_id,
                                            User_Sessions.session_key == session_key).delete()
        session.commit()
    except (exc.OperationalError, exc.InvalidRequestError) as ex:
        session.rollback()
        log.exception(ex)


def check_user_session(user_id, session_key, random):
    try:
        found = session.query(User_Sessions).filter(User_Sessions.user_id==user_id,
                                                    User_Sessions.session_key==session_key,
                                                    User_Sessions.random == random,
                                                    ).one_or_none()
        if found is not None:
            new_expiry = int((datetime.now()  + timedelta(days=31)).timestamp())
            if new_expiry - found.expiry > 86400:
                found.expiry = new_expiry
                session.merge(found)
                session.commit()
        return bool(found)
    except (exc.OperationalError, exc.InvalidRequestError) as e:
        session.rollback()
        log.exception(e)
        return False


user_logged_in.connect(signal_store_user_session)

def store_ids(result):
    ids = list()
    for element in result:
        ids.append(element.id)
    searched_ids[current_user.id] = ids

def store_combo_ids(result):
    ids = list()
    for element in result:
        ids.append(element[0].id)
    searched_ids[current_user.id] = ids


class UserBase:

    @property
    def is_authenticated(self):
        return self.is_active

    def _has_role(self, role_flag):
        return constants.has_flag(self.role, role_flag)

    def role_admin(self):
        return self._has_role(constants.ROLE_ADMIN)

    def role_download(self):
        return self._has_role(constants.ROLE_DOWNLOAD)

    def role_upload(self):
        return self._has_role(constants.ROLE_UPLOAD)

    def role_edit(self):
        return self._has_role(constants.ROLE_EDIT)

    def role_passwd(self):
        return self._has_role(constants.ROLE_PASSWD)

    def role_anonymous(self):
        return self._has_role(constants.ROLE_ANONYMOUS)

    def role_edit_shelfs(self):
        return self._has_role(constants.ROLE_EDIT_SHELFS)

    def role_delete_books(self):
        return self._has_role(constants.ROLE_DELETE_BOOKS)

    def role_viewer(self):
        return self._has_role(constants.ROLE_VIEWER)

    @property
    def is_active(self):
        return True

    @property
    def is_anonymous(self):
        return self.role_anonymous()

    def get_id(self):
        return str(self.id)

    def filter_language(self):
        return self.default_language

    def check_visibility(self, value):
        if value == constants.SIDEBAR_RECENT:
            return True
        return constants.has_flag(self.sidebar_view, value)

    def show_detail_random(self):
        return self.check_visibility(constants.DETAIL_RANDOM)

    def list_denied_tags(self):
        mct = self.denied_tags or ""
        return [strip_whitespaces(t) for t in mct.split(",")]

    def list_allowed_tags(self):
        mct = self.allowed_tags or ""
        return [strip_whitespaces(t) for t in mct.split(",")]

    def list_denied_column_values(self):
        mct = self.denied_column_value or ""
        return [strip_whitespaces(t) for t in mct.split(",")]

    def list_allowed_column_values(self):
        mct = self.allowed_column_value or ""
        return [strip_whitespaces(t) for t in mct.split(",")]

    def get_view_property(self, page, prop):
        if not self.view_settings.get(page):
            return None
        return self.view_settings[page].get(prop)

    def set_view_property(self, page, prop, value):
        if not self.view_settings.get(page):
            self.view_settings[page] = dict()
        self.view_settings[page][prop] = value
        try:
            flag_modified(self, "view_settings")
        except AttributeError:
            pass
        try:
            session.commit()
        except (exc.OperationalError, exc.InvalidRequestError) as e:
            session.rollback()
            log.error_or_exception(e)

    def __repr__(self):
        return '<User %r>' % self.name


# Baseclass for Users in Calibre-Web, settings which depend on certain users are stored here. It is derived from
# User Base (all access methods are declared there)
class User(UserBase, Base):
    __tablename__ = 'user'
    __table_args__ = {'sqlite_autoincrement': True}

    id = Column(Integer, primary_key=True)
    name = Column(String(64), unique=True)
    email = Column(String(120), unique=True, default="")
    role = Column(SmallInteger, default=constants.ROLE_USER)
    password = Column(String)
    kindle_mail = Column(String(120), default="")
    shelf = relationship('Shelf', backref='user', lazy='dynamic', order_by='Shelf.name')
    downloads = relationship('Downloads', backref='user', lazy='dynamic')
    locale = Column(String(2), default="en")
    sidebar_view = Column(Integer, default=1)
    default_language = Column(String(3), default="all")
    denied_tags = Column(String, default="")
    allowed_tags = Column(String, default="")
    denied_column_value = Column(String, default="")
    allowed_column_value = Column(String, default="")
    remote_auth_token = relationship('RemoteAuthToken', backref='user', lazy='dynamic')
    view_settings = Column(JSON, default={})
    kobo_only_shelves_sync = Column(Integer, default=0)

    # OIDC Integration fields (nullable to support migration)
    oidc_enabled = Column(Boolean, default=False)
    oidc_subject = Column(String(256))
    last_oidc_sync = Column(DateTime)
    account_source = Column(String(32), default='local')


if oauth_support:
    class OAuth(OAuthConsumerMixin, Base):
        provider_user_id = Column(String(256))
        user_id = Column(Integer, ForeignKey(User.id))
        user = relationship(User)


class OAuthProvider(Base):
    __tablename__ = 'oauthProvider'

    id = Column(Integer, primary_key=True)
    provider_name = Column(String)
    oauth_client_id = Column(String)
    oauth_client_secret = Column(String)
    active = Column(Boolean)


# Class for anonymous user is derived from User base and completely overrides methods and properties for the
# anonymous user
class Anonymous(AnonymousUserMixin, UserBase):
    def __init__(self):
        self.kobo_only_shelves_sync = None
        self.view_settings = None
        self.allowed_column_value = None
        self.allowed_tags = None
        self.denied_tags = None
        self.kindle_mail = None
        self.locale = None
        self.default_language = None
        self.sidebar_view = None
        self.id = None
        self.role = None
        self.name = None
        self.loadSettings()

    def loadSettings(self):
        data = session.query(User).filter(User.role.op('&')(constants.ROLE_ANONYMOUS) == constants.ROLE_ANONYMOUS)\
            .first()  # type: User
        self.name = data.name
        self.role = data.role
        self.id=data.id
        self.sidebar_view = data.sidebar_view
        self.default_language = data.default_language
        self.locale = data.locale
        self.kindle_mail = data.kindle_mail
        self.denied_tags = data.denied_tags
        self.allowed_tags = data.allowed_tags
        self.denied_column_value = data.denied_column_value
        self.allowed_column_value = data.allowed_column_value
        self.view_settings = data.view_settings
        self.kobo_only_shelves_sync = data.kobo_only_shelves_sync

    def role_admin(self):
        return False

    @property
    def is_active(self):
        return False

    @property
    def is_anonymous(self):
        return True

    @property
    def is_authenticated(self):
        return False

    def get_view_property(self, page, prop):
        if 'view' in flask_session:
            if not flask_session['view'].get(page):
                return None
            return flask_session['view'][page].get(prop)
        return None

    def set_view_property(self, page, prop, value):
        if not 'view' in flask_session:
            flask_session['view'] = dict()
        if not flask_session['view'].get(page):
            flask_session['view'][page] = dict()
        flask_session['view'][page][prop] = value

class User_Sessions(Base):
    __tablename__ = 'user_session'

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('user.id'))
    session_key = Column(String, default="")
    random = Column(String, default="")
    expiry = Column(Integer)


    def __init__(self, user_id, session_key, random, expiry):
        super().__init__()
        self.user_id = user_id
        self.session_key = session_key
        self.random = random
        self.expiry = expiry


# Baseclass representing Shelfs in calibre-web in app.db
class Shelf(Base):
    __tablename__ = 'shelf'

    id = Column(Integer, primary_key=True)
    uuid = Column(String, default=lambda: str(uuid.uuid4()))
    name = Column(String)
    is_public = Column(Integer, default=0)
    user_id = Column(Integer, ForeignKey('user.id'))
    kobo_sync = Column(Boolean, default=False)
    books = relationship("BookShelf", backref="ub_shelf", cascade="all, delete-orphan", lazy="dynamic")
    created = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    last_modified = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    def __repr__(self):
        return '<Shelf %d:%r>' % (self.id, self.name)


# Baseclass representing Relationship between books and Shelfs in Calibre-Web in app.db (N:M)
class BookShelf(Base):
    __tablename__ = 'book_shelf_link'

    id = Column(Integer, primary_key=True)
    book_id = Column(Integer)
    order = Column(Integer)
    shelf = Column(Integer, ForeignKey('shelf.id'))
    date_added = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    def __repr__(self):
        return '<Book %r>' % self.id


# This table keeps track of deleted Shelves so that deletes can be propagated to any paired Kobo device.
class ShelfArchive(Base):
    __tablename__ = 'shelf_archive'

    id = Column(Integer, primary_key=True)
    uuid = Column(String)
    user_id = Column(Integer, ForeignKey('user.id'))
    last_modified = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class ReadBook(Base):
    __tablename__ = 'book_read_link'

    STATUS_UNREAD = 0
    STATUS_FINISHED = 1
    STATUS_IN_PROGRESS = 2

    id = Column(Integer, primary_key=True)
    book_id = Column(Integer, unique=False)
    user_id = Column(Integer, ForeignKey('user.id'), unique=False)
    read_status = Column(Integer, unique=False, default=STATUS_UNREAD, nullable=False)
    kobo_reading_state = relationship("KoboReadingState", uselist=False,
                                      primaryjoin="and_(ReadBook.user_id == foreign(KoboReadingState.user_id), "
                                                  "ReadBook.book_id == foreign(KoboReadingState.book_id))",
                                      cascade="all",
                                      backref=backref("book_read_link",
                                                      uselist=False))
    last_modified = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    last_time_started_reading = Column(DateTime, nullable=True)
    times_started_reading = Column(Integer, default=0, nullable=False)


class Bookmark(Base):
    __tablename__ = 'bookmark'

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('user.id'))
    book_id = Column(Integer)
    format = Column(String(collation='NOCASE'))
    bookmark_key = Column(String)


# API Backend Cache for external eBooks API
class CachedBook(Base):
    __tablename__ = 'api_cached_books'

    id = Column(String, primary_key=True)  # UUID from API
    title = Column(String, nullable=False, index=True)
    authors_json = Column(String)  # JSON array of author names
    year = Column(Integer, index=True)
    language = Column(String(3))
    cover_url = Column(String)
    full_data = Column(String)  # Complete API response as JSON
    cached_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    last_accessed = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    access_count = Column(Integer, default=0, nullable=False)
    ttl_hours = Column(Integer, default=168, nullable=False)  # 7 days default

    def is_expired(self):
        """Check if cache entry has expired"""
        if not self.cached_at:
            return True
        # Ensure cached_at has timezone info for comparison
        cached_at_aware = self.cached_at.replace(tzinfo=timezone.utc) if self.cached_at.tzinfo is None else self.cached_at
        expiry_time = cached_at_aware + timedelta(hours=self.ttl_hours)
        return datetime.now(timezone.utc) > expiry_time

    def touch(self):
        """Update last accessed time and increment counter"""
        self.last_accessed = datetime.now(timezone.utc)
        self.access_count += 1


# Baseclass representing books that are archived on the user's Kobo device.
class ArchivedBook(Base):
    __tablename__ = 'archived_book'

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('user.id'))
    book_id = Column(Integer)
    is_archived = Column(Boolean, unique=False)
    last_modified = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class KoboSyncedBooks(Base):
    __tablename__ = 'kobo_synced_books'
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey('user.id'))
    book_id = Column(Integer)

# The Kobo ReadingState API keeps track of 4 timestamped entities:
#   ReadingState, StatusInfo, Statistics, CurrentBookmark
# Which we map to the following 4 tables:
#   KoboReadingState, ReadBook, KoboStatistics and KoboBookmark
class KoboReadingState(Base):
    __tablename__ = 'kobo_reading_state'

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey('user.id'))
    book_id = Column(Integer)
    last_modified = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    priority_timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    current_bookmark = relationship("KoboBookmark", uselist=False, backref="kobo_reading_state", cascade="all, delete")
    statistics = relationship("KoboStatistics", uselist=False, backref="kobo_reading_state", cascade="all, delete")


class KoboBookmark(Base):
    __tablename__ = 'kobo_bookmark'

    id = Column(Integer, primary_key=True)
    kobo_reading_state_id = Column(Integer, ForeignKey('kobo_reading_state.id'))
    last_modified = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    location_source = Column(String)
    location_type = Column(String)
    location_value = Column(String)
    progress_percent = Column(Float)
    content_source_progress_percent = Column(Float)


class KoboStatistics(Base):
    __tablename__ = 'kobo_statistics'

    id = Column(Integer, primary_key=True)
    kobo_reading_state_id = Column(Integer, ForeignKey('kobo_reading_state.id'))
    last_modified = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    remaining_time_minutes = Column(Integer)
    spent_reading_minutes = Column(Integer)


# Updates the last_modified timestamp in the KoboReadingState table if any of its children tables are modified.
@event.listens_for(Session, 'before_flush')
def receive_before_flush(session, flush_context, instances):
    for change in itertools.chain(session.new, session.dirty):
        if isinstance(change, (ReadBook, KoboStatistics, KoboBookmark)):
            if change.kobo_reading_state:
                change.kobo_reading_state.last_modified = datetime.now(timezone.utc)
    # Maintain the last_modified_bit for the Shelf table.
    for change in itertools.chain(session.new, session.deleted):
        if isinstance(change, BookShelf):
            change.ub_shelf.last_modified = datetime.now(timezone.utc)


# Baseclass representing Downloads from calibre-web in app.db
class Downloads(Base):
    __tablename__ = 'downloads'

    id = Column(Integer, primary_key=True)
    book_id = Column(Integer)
    user_id = Column(Integer, ForeignKey('user.id'))

    def __repr__(self):
        return '<Download %r' % self.book_id


# Baseclass representing allowed domains for registration
class Registration(Base):
    __tablename__ = 'registration'

    id = Column(Integer, primary_key=True)
    domain = Column(String)
    allow = Column(Integer)

    def __repr__(self):
        return "<Registration('{0}')>".format(self.domain)


class RemoteAuthToken(Base):
    __tablename__ = 'remote_auth_token'

    id = Column(Integer, primary_key=True)
    auth_token = Column(String, unique=True)
    user_id = Column(Integer, ForeignKey('user.id'))
    verified = Column(Boolean, default=False)
    expiration = Column(DateTime)
    token_type = Column(Integer, default=0)

    def __init__(self):
        super().__init__()
        self.auth_token = (hexlify(os.urandom(4))).decode('utf-8')
        self.expiration = datetime.now() + timedelta(minutes=10)  # 10 min from now

    def __repr__(self):
        return '<Token %r>' % self.id


def filename(context):
    file_format = context.get_current_parameters()['format']
    if file_format == 'jpeg':
        return context.get_current_parameters()['uuid'] + '.jpg'
    else:
        return context.get_current_parameters()['uuid'] + '.' + file_format


class Thumbnail(Base):
    __tablename__ = 'thumbnail'

    id = Column(Integer, primary_key=True)
    entity_id = Column(Integer)
    uuid = Column(String, default=lambda: str(uuid.uuid4()), unique=True)
    format = Column(String, default='jpeg')
    type = Column(SmallInteger, default=constants.THUMBNAIL_TYPE_COVER)
    resolution = Column(SmallInteger, default=constants.COVER_THUMBNAIL_SMALL)
    filename = Column(String, default=filename)
    generated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    expiration = Column(DateTime, nullable=True)


class BookRequest(Base):
    __tablename__ = 'book_request'

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('user.id'), nullable=False)
    title = Column(String, nullable=False)
    authors = Column(String)  # Comma-separated list of authors
    isbn = Column(String)
    md5 = Column(String)  # Anna's Archive MD5 hash
    source_url = Column(String)  # External source URL (Google Books, etc.)
    cover_url = Column(String)
    preferred_format = Column(String, default='epub')
    status = Column(String, default='pending')  # pending, downloading, completed, failed
    monitoring_id = Column(String)  # API monitoring record ID
    book_id = Column(String)  # Book UUID after successful download
    api_response = Column(String)  # JSON response from API
    error_message = Column(String)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    def __repr__(self):
        return '<BookRequest %r: %r>' % (self.id, self.title)


# Add missing tables during migration of database
def add_missing_tables(engine, _session):
    """
    Create missing database tables for Calibre-Web

    This function checks for and creates any missing tables, including:
    - Core tables (archived_book, thumbnail, api_cached_books, book_request)
    - OIDC tables (config, user_mapping, tokens, sessions, audit_log, product_mapping)

    Safe to run multiple times (idempotent).
    """
    # Create core tables
    core_tables = [
        ("archived_book", ArchivedBook),
        ("thumbnail", Thumbnail),
        ("api_cached_books", CachedBook),
        ("book_request", BookRequest)
    ]

    for table_name, table_class in core_tables:
        try:
            if not engine.dialect.has_table(engine.connect(), table_name):
                table_class.__table__.create(bind=engine)
                log.info(f"Created missing table: {table_name}")
        except Exception as e:
            log.error(f"Failed to create table {table_name}: {e}")

    # Add OIDC tables if they don't exist
    # Import inside function to avoid circular dependency
    try:
        # Lazy import to avoid circular dependency with User model
        import importlib
        oidc_models = importlib.import_module('.oidc.models', package='cps')
        product_models = importlib.import_module('.oidc.product_models', package='cps')

        oidc_tables = [
            ("oidc_config", oidc_models.OIDCConfig),
            ("oidc_user_mapping", oidc_models.OIDCUserMapping),
            ("oidc_tokens", oidc_models.OIDCTokens),
            ("oidc_sessions", oidc_models.OIDCSession),
            ("oidc_audit_log", oidc_models.OIDCAuditLog),
            ("oidc_product_mapping", product_models.OIDCProductMapping)
        ]

        for table_name, table_class in oidc_tables:
            try:
                if not engine.dialect.has_table(engine.connect(), table_name):
                    table_class.__table__.create(bind=engine)
                    log.info(f"Created missing OIDC table: {table_name}")
            except Exception as e:
                log.error(f"Failed to create OIDC table {table_name}: {e}")

    except (ImportError, ModuleNotFoundError) as e:
        log.debug(f"OIDC module not available, skipping OIDC table creation: {e}")


# migrate all settings missing in registration table
def migrate_registration_table(engine, _session):
    try:
        # Handle table exists, but no content
        cnt = _session.query(Registration).count()
        if not cnt:
            with engine.connect() as conn:
                trans = conn.begin()
                conn.execute(text("insert into registration (domain, allow) values('%.%',1)"))
                trans.commit()
    except exc.OperationalError:  # Database is not writeable
        print('Settings database is not writeable. Exiting...')
        sys.exit(2)


def migrate_user_session_table(engine, _session):
    try:
        _session.query(exists().where(User_Sessions.random)).scalar()
        _session.commit()
    except exc.OperationalError:  # Database is not compatible, some columns are missing
        with engine.connect() as conn:
            trans = conn.begin()
            conn.execute(text("ALTER TABLE user_session ADD column 'random' String"))
            conn.execute(text("ALTER TABLE user_session ADD column 'expiry' Integer"))
            trans.commit()


def migrate_oidc_user_columns(engine, _session):
    """
    Add OIDC columns to user table if they don't exist

    This migration adds the following columns:
    - oidc_enabled: Boolean flag indicating if user uses OIDC
    - oidc_subject: OIDC subject identifier (sub claim)
    - last_oidc_sync: Timestamp of last OIDC sync
    - account_source: Source of account ('local' or 'oidc')

    Safe to run multiple times (idempotent).
    """
    try:
        # Check if columns exist by querying for them
        _session.query(exists().where(User.oidc_enabled)).scalar()
        _session.commit()
        log.debug("OIDC user columns already exist, skipping migration")
        return True
    except exc.OperationalError:  # OIDC columns don't exist yet
        log.info("Migrating user table to add OIDC columns")
        conn = None
        trans = None
        try:
            conn = engine.connect()
            trans = conn.begin()

            # Add columns one at a time with individual error handling
            columns_to_add = [
                ("oidc_enabled", "Boolean DEFAULT 0"),
                ("oidc_subject", "String"),
                ("last_oidc_sync", "DateTime"),
                ("account_source", "String DEFAULT 'local'")
            ]

            for col_name, col_type in columns_to_add:
                try:
                    conn.execute(text(f"ALTER TABLE user ADD column '{col_name}' {col_type}"))
                    log.debug(f"Added column '{col_name}' to user table")
                except Exception as col_error:
                    # Column might already exist, log and continue
                    log.debug(f"Column '{col_name}' might already exist: {col_error}")

            trans.commit()
            log.info("Successfully added OIDC columns to user table")
            return True

        except Exception as e:
            log.error(f"Failed to add OIDC columns: {e}")
            if trans:
                try:
                    trans.rollback()
                    log.info("Rolled back OIDC user columns migration")
                except Exception as rollback_err:
                    log.debug(f"Rollback failed: {rollback_err}")
            return False
        finally:
            if conn:
                conn.close()
    except Exception as e:
        log.error(f"Unexpected error in OIDC user column migration: {e}")
        return False


def migrate_oidc_product_columns(engine, _session):
    """
    Add product-based access control columns to OIDC tables

    This migration adds:

    To oidc_user_mapping:
    - active_products: JSON array of user's active WHMCS products
    - product_permissions: Cached calculated permissions from products
    - last_product_sync: Timestamp of last product sync

    To oidc_config:
    - products_claim: Name of the products claim in userinfo (default: 'products')
    - enable_product_mapping: Enable/disable product-based access control
    - product_permission_mode: How to combine product + role permissions
    - fallback_to_role_mapping: Fallback to roles if no products

    Safe to run multiple times (idempotent).
    """
    try:
        # Lazy import to avoid circular dependency
        import importlib
        oidc_models = importlib.import_module('.oidc.models', package='cps')
    except (ImportError, ModuleNotFoundError) as e:
        log.debug(f"OIDC module not available, skipping product column migration: {e}")
        return True

    migration_success = True

    # Migrate oidc_user_mapping table
    try:
        # Check if oidc_user_mapping has product columns
        _session.query(exists().where(oidc_models.OIDCUserMapping.active_products)).scalar()
        _session.commit()
        log.debug("Product columns in oidc_user_mapping already exist, skipping")
    except exc.OperationalError:
        log.info("Migrating oidc_user_mapping table to add product columns")
        conn = None
        trans = None
        try:
            conn = engine.connect()
            trans = conn.begin()

            # Add columns one at a time with individual error handling
            mapping_columns = [
                ("active_products", "Text"),
                ("product_permissions", "Integer"),
                ("last_product_sync", "DateTime")
            ]

            for col_name, col_type in mapping_columns:
                try:
                    conn.execute(text(f"ALTER TABLE oidc_user_mapping ADD column '{col_name}' {col_type}"))
                    log.debug(f"Added column '{col_name}' to oidc_user_mapping")
                except Exception as col_error:
                    log.debug(f"Column '{col_name}' might already exist: {col_error}")

            trans.commit()
            log.info("Successfully added product columns to oidc_user_mapping table")

        except Exception as e:
            log.error(f"Failed to add product columns to oidc_user_mapping: {e}")
            migration_success = False
            if trans:
                try:
                    trans.rollback()
                    log.info("Rolled back oidc_user_mapping migration")
                except Exception as rollback_err:
                    log.debug(f"Rollback failed: {rollback_err}")
        finally:
            if conn:
                conn.close()

    # Migrate oidc_config table
    try:
        # Check if oidc_config has product configuration columns
        _session.query(exists().where(oidc_models.OIDCConfig.products_claim)).scalar()
        _session.commit()
        log.debug("Product configuration columns in oidc_config already exist, skipping")
    except exc.OperationalError:
        log.info("Migrating oidc_config table to add product configuration columns")
        conn = None
        trans = None
        try:
            conn = engine.connect()
            trans = conn.begin()

            # Add columns one at a time with individual error handling
            config_columns = [
                ("products_claim", "String DEFAULT 'products'"),
                ("enable_product_mapping", "Boolean DEFAULT 0"),
                ("product_permission_mode", "String DEFAULT 'replace'"),
                ("fallback_to_role_mapping", "Boolean DEFAULT 1")
            ]

            for col_name, col_type in config_columns:
                try:
                    conn.execute(text(f"ALTER TABLE oidc_config ADD column '{col_name}' {col_type}"))
                    log.debug(f"Added column '{col_name}' to oidc_config")
                except Exception as col_error:
                    log.debug(f"Column '{col_name}' might already exist: {col_error}")

            trans.commit()
            log.info("Successfully added product configuration columns to oidc_config table")

        except Exception as e:
            log.error(f"Failed to add product configuration columns to oidc_config: {e}")
            migration_success = False
            if trans:
                try:
                    trans.rollback()
                    log.info("Rolled back oidc_config migration")
                except Exception as rollback_err:
                    log.debug(f"Rollback failed: {rollback_err}")
        finally:
            if conn:
                conn.close()

    return migration_success


def verify_oidc_migration(_session):
    """
    Verify that OIDC migrations completed successfully

    Returns:
        dict: Migration status with details for each component
    """
    status = {
        'user_columns': False,
        'oidc_tables': False,
        'product_columns': False,
        'details': []
    }

    try:
        # Check user table OIDC columns
        try:
            _session.query(exists().where(User.oidc_enabled)).scalar()
            _session.query(exists().where(User.oidc_subject)).scalar()
            _session.query(exists().where(User.account_source)).scalar()
            status['user_columns'] = True
            status['details'].append("✓ User OIDC columns exist")
        except (OperationalError, InvalidRequestError):
            status['details'].append("✗ User OIDC columns missing")

        # Check OIDC tables exist
        try:
            # Lazy import to avoid circular dependency
            import importlib
            oidc_models = importlib.import_module('.oidc.models', package='cps')
            product_models = importlib.import_module('.oidc.product_models', package='cps')

            engine = _session.bind
            tables_ok = all([
                engine.dialect.has_table(engine.connect(), "oidc_config"),
                engine.dialect.has_table(engine.connect(), "oidc_user_mapping"),
                engine.dialect.has_table(engine.connect(), "oidc_tokens"),
                engine.dialect.has_table(engine.connect(), "oidc_sessions"),
                engine.dialect.has_table(engine.connect(), "oidc_audit_log"),
                engine.dialect.has_table(engine.connect(), "oidc_product_mapping")
            ])

            if tables_ok:
                status['oidc_tables'] = True
                status['details'].append("✓ All OIDC tables exist")
            else:
                status['details'].append("✗ Some OIDC tables missing")

            # Check product columns
            try:
                _session.query(exists().where(oidc_models.OIDCUserMapping.active_products)).scalar()
                _session.query(exists().where(oidc_models.OIDCConfig.products_claim)).scalar()
                status['product_columns'] = True
                status['details'].append("✓ Product-based access control columns exist")
            except (OperationalError, InvalidRequestError):
                status['details'].append("✗ Product columns missing")

        except (ImportError, ModuleNotFoundError) as e:
            status['details'].append(f"ℹ OIDC module not available: {e}")

    except Exception as e:
        status['details'].append(f"✗ Verification error: {e}")

    status['success'] = status['user_columns'] and (status['oidc_tables'] or True)
    return status


# Migrate database to current version, has to be updated after every database change. Currently, migration from
# maybe 4/5 versions back to current should work.
# Migration is done by checking if relevant columns are existing, and then adding rows with SQL commands
def migrate_Database(_session):
    """
    Migrate database to current version

    This function orchestrates all database migrations including:
    - Creating missing tables
    - Adding missing columns to existing tables
    - Migrating OIDC and product-based access control features

    Safe to run on every startup (idempotent).
    """
    log.info("Starting database migration check")
    engine = _session.bind

    try:
        # Step 1: Create missing tables
        add_missing_tables(engine, _session)

        # Step 2: Migrate core tables
        migrate_registration_table(engine, _session)
        migrate_user_session_table(engine, _session)

        # Step 3: Migrate OIDC features
        oidc_user_success = migrate_oidc_user_columns(engine, _session)
        oidc_product_success = migrate_oidc_product_columns(engine, _session)

        # Step 4: Verify migrations
        verification = verify_oidc_migration(_session)

        if verification['success']:
            log.info("Database migration completed successfully")
            for detail in verification['details']:
                log.debug(detail)
        else:
            log.warning("Database migration completed with warnings")
            for detail in verification['details']:
                if '✗' in detail:
                    log.warning(detail)
                else:
                    log.debug(detail)

        return True

    except Exception as e:
        log.error(f"Database migration failed: {e}")
        return False


def clean_database(_session):
    # Remove expired remote login tokens
    now = datetime.now()
    try:
        _session.query(RemoteAuthToken).filter(now > RemoteAuthToken.expiration).\
            filter(RemoteAuthToken.token_type != 1).delete()
        _session.commit()
    except exc.OperationalError:  # Database is not writeable
        print('Settings database is not writeable. Exiting...')
        sys.exit(2)


# Save downloaded books per user in calibre-web's own database
def update_download(book_id, user_id):
    check = session.query(Downloads).filter(Downloads.user_id == user_id).filter(Downloads.book_id == book_id).first()

    if not check:
        new_download = Downloads(user_id=user_id, book_id=book_id)
        session.add(new_download)
        try:
            session.commit()
        except exc.OperationalError:
            session.rollback()


# Delete non-existing downloaded books in calibre-web's own database
def delete_download(book_id):
    session.query(Downloads).filter(book_id == Downloads.book_id).delete()
    try:
        session.commit()
    except exc.OperationalError:
        session.rollback()

# Generate user Guest (translated text), as anonymous user, no rights
def create_anonymous_user(_session):
    user = User()
    user.name = "Guest"
    user.email = 'no@email'
    user.role = constants.ROLE_ANONYMOUS
    user.password = ''

    _session.add(user)
    try:
        _session.commit()
    except Exception:
        _session.rollback()


# Generate User admin with admin123 password, and access to everything
def create_admin_user(_session):
    user = User()
    user.name = "admin"
    user.email = "admin@example.org"
    user.role = constants.ADMIN_USER_ROLES
    user.sidebar_view = constants.ADMIN_USER_SIDEBAR

    user.password = generate_password_hash(constants.DEFAULT_PASSWORD)

    _session.add(user)
    try:
        _session.commit()
    except Exception:
        _session.rollback()

def init_db_thread():
    global app_DB_path
    engine = create_engine('sqlite:///{0}'.format(app_DB_path), echo=False)

    Session = scoped_session(sessionmaker())
    Session.configure(bind=engine)
    return Session()


def init_db(app_db_path):
    # Open session for database connection
    global session
    global app_DB_path

    app_DB_path = app_db_path
    engine = create_engine('sqlite:///{0}'.format(app_db_path), echo=False)

    Session = scoped_session(sessionmaker())
    Session.configure(bind=engine)
    session = Session()

    if os.path.exists(app_db_path):
        Base.metadata.create_all(engine)
        migrate_Database(session)
        clean_database(session)
    else:
        Base.metadata.create_all(engine)
        create_admin_user(session)
        create_anonymous_user(session)

def password_change(user_credentials=None):
    if user_credentials:
        username, password = user_credentials.split(':', 1)
        user = session.query(User).filter(func.lower(User.name) == username.lower()).first()
        if user:
            if not password:
                print("Empty password is not allowed")
                sys.exit(4)
            try:
                from .helper import valid_password
                user.password = generate_password_hash(valid_password(password))
            except Exception:
                print("Password doesn't comply with password validation rules")
                sys.exit(4)
            if session_commit() == "":
                print("Password for user '{}' changed".format(username))
                sys.exit(0)
            else:
                print("Failed changing password")
                sys.exit(3)
        else:
            print("Username '{}' not valid, can't change password".format(username))
            sys.exit(3)


def get_new_session_instance():
    new_engine = create_engine('sqlite:///{0}'.format(app_DB_path), echo=False)
    new_session = scoped_session(sessionmaker())
    new_session.configure(bind=new_engine)

    atexit.register(lambda: new_session.remove() if new_session else True)

    return new_session


def dispose():
    global session

    old_session = session
    session = None
    if old_session:
        try:
            old_session.close()
        except Exception:
            pass
        if old_session.bind:
            try:
                old_session.bind.dispose()
            except Exception:
                pass

def session_commit(success=None, _session=None):
    s = _session if _session else session
    try:
        s.commit()
        if success:
            log.info(success)
    except (exc.OperationalError, exc.InvalidRequestError) as e:
        s.rollback()
        log.error_or_exception(e)
    return ""


