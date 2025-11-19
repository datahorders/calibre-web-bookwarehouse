# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Calibre-Web is a web application for browsing, reading, and downloading eBooks using a Calibre database. It's a Flask-based Python application with Bootstrap 3 frontend.

- **Main Entry Point**: `cps.py` (calls `cps/main.py`)
- **Core Package**: `cps/` directory contains all application logic
- **Python Version**: Requires Python 3.7+, tested with Python 3.8-3.13
- **Database**: Uses SQLAlchemy with two databases:
  - Calibre's `metadata.db` (read-only, managed by Calibre)
  - Application's `app.db` (user/config data, managed by Calibre-Web)

## Development Commands

### Running the Application

```bash
# Development mode (from repository root)
python cps.py

# Or using the package entrypoint
python -m cps.main

# With pip installation
cps
```

The application starts on `http://localhost:8083` by default.

### Translation Management

```bash
# Extract translatable strings
pybabel extract -F babel.cfg -k lazy_gettext -o messages.pot cps

# Update existing translations
pybabel update -i messages.pot -d cps/translations

# Compile translations after editing .po files
pybabel compile -d cps/translations
```

Translation files are in `cps/translations/`. The `iso_language_names.py` file is auto-generated from Calibre translations and should not be manually edited.

### Code Quality

```bash
# JavaScript linting (configuration in .eslintrc)
eslint cps/static/js/

# Static analysis is done by Codacy (configuration available but not auto-running)
```

### Testing

Testing is performed in a separate repository: https://github.com/OzzieIsaacs/calibre-web-test
- Uses unit tests and Selenium for system tests
- Automatically tested on Linux with Python 3.8

## Architecture Overview

### Application Structure

```
cps/
├── __init__.py          # Flask app creation, dependency checking
├── main.py              # Blueprint registration, app startup
├── web.py               # Main web routes (browsing, reading)
├── admin.py             # Admin interface routes
├── editbooks.py         # Book editing functionality
├── opds.py              # OPDS feed for eBook readers
├── kobo.py              # Kobo device sync
├── db.py                # Calibre database models (SQLAlchemy)
├── ub.py                # User/app database models
├── config_sql.py        # Configuration management
├── tasks/               # Background task modules
│   ├── convert.py       # eBook conversion tasks
│   ├── mail.py          # Email sending tasks
│   ├── thumbnail.py     # Cover thumbnail generation
│   └── ...
├── services/            # External service integrations
│   ├── worker.py        # Background worker thread
│   ├── goodreads_support.py
│   ├── gmail.py
│   └── simpleldap.py
├── metadata_provider/   # Metadata download plugins
├── templates/           # Jinja2 HTML templates
├── static/              # CSS, JavaScript, images
└── translations/        # i18n translation files
```

### Key Components

**Application Initialization** (`cps/__init__.py`, `cps/main.py`):
- Creates Flask app with security headers, CSRF protection, rate limiting
- Initializes two database connections (Calibre DB and app DB)
- Registers blueprints for different feature areas
- Sets up login manager, babel for i18n, scheduled tasks
- Background updater thread for self-updates

**Database Layer**:
- `db.py`: Calibre database models (Books, Authors, Tags, Series, etc.)
- `ub.py`: Application database models (User, Settings, RemoteAuthToken, etc.)
- `calibre_db`: CalibreDB class provides database abstraction
- Uses SQLAlchemy ORM with compatibility for SQLAlchemy 1.3-2.0

**Blueprints** (feature modules):
- `web`: Main browsing, reading, downloading
- `admin`: User management, configuration
- `editbooks`: Book metadata editing, file upload
- `opds`: OPDS catalog for eBook reader apps
- `kobo`: Kobo device synchronization
- `oauth_bb`: OAuth authentication (Google/GitHub)
- `search`: Book search functionality
- `shelf`: Custom shelves/collections

**Background Tasks** (`cps/tasks/`, `cps/services/worker.py`):
- WorkerThread manages asynchronous tasks
- Convert: eBook format conversion via Calibre
- Mail: Send books to eReaders via email
- Thumbnail: Generate cover thumbnails
- All tasks run in background thread pool

**Server Options** (`cps/server.py`):
- Default: Tornado WSGI server
- Optional: gevent for Google Drive integration
- Configurable host, port, SSL certificates

### Optional Feature Dependencies

The application supports optional features with separate dependencies (see `pyproject.toml`):
- `gdrive`: Google Drive integration for hosting library
- `gmail`: Gmail OAuth for sending books
- `goodreads`: Goodreads metadata integration
- `ldap`: LDAP authentication
- `oauth`: OAuth authentication (Google/GitHub)
- `metadata`: Enhanced metadata extraction (PDF, comics, audio)
- `comics`: Comic book (CBZ/CBR) support
- `kobo`: Kobo device sync

Install optional features: `pip install calibreweb[gdrive,oauth]`

### Configuration

- Runtime config stored in application database (`app.db`)
- CLI parameters handled by `CliParameter` class in `cps/cli.py`
- Configuration UI in admin interface
- Calibre database path must point to directory containing `metadata.db`

## Development Guidelines

### Code Compatibility

- **Python 3 only** (Python 2 no longer supported)
- Test on both **Windows and Linux** when working with OS-specific features
- SQLAlchemy 1.3-2.0 compatibility maintained with feature detection
- Flask/Werkzeug version compatibility handling in place

### Security

- CSRF protection enabled via Flask-WTF
- Rate limiting on OPDS and Kobo endpoints
- Content Security Policy headers configured
- Session protection (strong/basic modes)
- Password hashing with Werkzeug security

### File Operations

- Calibre database is **read-only** for metadata queries
- Book uploads/edits modify filesystem and Calibre DB via `editbooks.py`
- Google Drive support via `gdriveutils.py` for cloud-hosted libraries
- Cover extraction uses Imagemagick (Wand library)

### Adding New Features

When creating pull requests with significant new features:
- Target the **development branch** (not master)
- Consider writing tests for the separate test repository
- Update translations if adding user-facing strings
- Check ESLint compliance for JavaScript changes

## Common Patterns

### Database Queries

```python
# Access Calibre database
from . import calibre_db
books = calibre_db.session.query(db.Books).all()

# Access application database
from . import ub
users = ub.session.query(ub.User).all()
```

### Background Tasks

```python
from .services.worker import WorkerThread
# Add task to background worker
WorkerThread.add(user, TaskConvert(...))
```

### Translations

```python
from flask_babel import gettext as _
message = _("Translatable string")
```

### Login Requirements

```python
from .usermanagement import login_required_if_no_ano, user_login_required
# Requires login if anonymous browsing disabled
@login_required_if_no_ano
# Always requires login
@user_login_required
```

## External Integrations

- **Calibre binaries**: For on-the-fly eBook conversion (ebook-convert)
- **Kepubify**: For Kobo EPUB conversion
- **Imagemagick**: Cover extraction (via Wand library)
- **Ghostscript**: PDF cover extraction on Windows

## Configuration Notes

- First run creates default admin user: `admin` / `admin123`
- Application stores config in SQLite database (separate from Calibre DB)
- Calibre database path must be set in admin interface after first run
- Optional features require configuration (LDAP, OAuth, Google Drive, etc.)
- use swagger whenever using the api. https://bookwarehouse.arkyn.tech/swagger/index.html