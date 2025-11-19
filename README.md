Some features need the extension of the Book Warehouse API to finish (Wildcardsearch for author letter search; 
endpoints for series, authors, publishers; request is failing on final import)

-------------
# Calibre-Web

Calibre-Web is a web app that offers a clean and intuitive interface for browsing, reading, and downloading eBooks using a valid [Calibre](https://calibre-ebook.com) database.

[![License](https://img.shields.io/github/license/janeczku/calibre-web?style=flat-square)](https://github.com/janeczku/calibre-web/blob/master/LICENSE)
![Commit Activity](https://img.shields.io/github/commit-activity/w/janeczku/calibre-web?logo=github&style=flat-square&label=commits)
[![All Releases](https://img.shields.io/github/downloads/janeczku/calibre-web/total?logo=github&style=flat-square)](https://github.com/janeczku/calibre-web/releases)
[![PyPI](https://img.shields.io/pypi/v/calibreweb?logo=pypi&logoColor=fff&style=flat-square)](https://pypi.org/project/calibreweb/)
[![PyPI - Downloads](https://img.shields.io/pypi/dm/calibreweb?logo=pypi&logoColor=fff&style=flat-square)](https://pypi.org/project/calibreweb/)
[![Discord](https://img.shields.io/discord/838810113564344381?label=Discord&logo=discord&style=flat-square)](https://discord.gg/h2VsJ2NEfB)

<details>
<summary><strong>Table of Contents</strong> (click to expand)</summary>

1. [About](#calibre-web)
2. [Features](#features)
3. [Installation](#installation)
   - [Docker Deployment (Recommended)](#docker-deployment-recommended)
   - [Installation via pip](#installation-via-pip)
   - [Quick Start](#quick-start)
   - [Requirements](#requirements)
4. [Storage Backends](#storage-backends)
5. [Configuration](#configuration)
6. [Docker Images](#docker-images)
7. [Troubleshooting](#troubleshooting)
8. [Contributor Recognition](#contributor-recognition)
9. [Contact](#contact)
10. [Contributing to Calibre-Web](#contributing-to-calibre-web)

</details>

*This software is a fork of [library](https://github.com/mutschler/calibreserver) and licensed under the GPL v3 License.*

![Main screen](https://gitlab.zenterprise.org/zendrive-users/calibre-web/-/blob/main/main.png?ref_type=heads)

## Features

- Modern and responsive Bootstrap 3 HTML5 interface
- Full graphical setup
- Comprehensive user management with fine-grained per-user permissions
- Admin interface
- Multilingual user interface supporting 20+ languages ([supported languages](https://github.com/janeczku/calibre-web/wiki/Translation-Status))
- OPDS feed for eBook reader apps
- Advanced search and filtering options
- Custom book collection (shelves) creation
- eBook metadata editing and deletion support
- Metadata download from various sources (extensible via plugins)
- eBook conversion through Calibre binaries
- eBook download restriction to logged-in users
- Public user registration support
- Send eBooks to E-Readers with a single click
- Sync Kobo devices with your Calibre library
- In-browser eBook reading support for multiple formats
- Upload new books in various formats, including audio formats
- Calibre Custom Columns support
- Content hiding based on categories and Custom Column content per user
- Self-update capability
- "Magic Link" login for easy access on eReaders
- LDAP, Google/GitHub OAuth, and proxy authentication support
- **Pluggable storage backends** for flexible deployment options

## Installation

### Docker Deployment (Recommended)

Calibre-Web can be deployed using Docker with environment variable configuration for flexible storage backend options.

#### Using Docker Compose

Create a `docker-compose.yml` file:

```yaml
version: '3.8'

services:
  calibre-web:
    image: linuxserver/calibre-web:latest
    container_name: calibre-web
    environment:
      - PUID=1000
      - PGID=1000
      - TZ=America/New_York

      # Storage backend configuration (optional)
      # Default: calibre (standard filesystem)
      - CALIBRE_WEB_STORAGE_BACKEND=calibre

      # For Calibre filesystem backend
      - CALIBRE_LIBRARY_PATH=/books

    volumes:
      - ./config:/config
      - ./books:/books
    ports:
      - 8083:8083
    restart: unless-stopped
```

Start the container:

```bash
docker compose up -d
```

Access Calibre-Web at `http://localhost:8083`

**Default credentials:**
- Username: `admin`
- Password: `admin123`

#### Alternative Storage Backends

Calibre-Web supports pluggable storage backends. To use a remote storage backend (e.g., EbookProxyDB):

```yaml
environment:
  - CALIBRE_WEB_STORAGE_BACKEND=ebookproxydb
  - EBOOKPROXYDB_API_ENDPOINT=https://your-api.example.com
  - EBOOKPROXYDB_API_KEY=your_api_key_here
  - EBOOKPROXYDB_CACHE_TTL=3600
  - EBOOKPROXYDB_CACHE_BACKEND=redis
  - EBOOKPROXYDB_REDIS_URL=redis://redis:6379/0
```

See [Storage Backends](#storage-backends) for more details.

### Installation via pip

For traditional Python-based installation:

1. **Create a virtual environment**: Isolate your Calibre-Web installation to avoid dependency conflicts.
   ```bash
   python3 -m venv calibre-web-env
   ```

2. **Activate the virtual environment**:
   ```bash
   source calibre-web-env/bin/activate
   ```

3. **Install Calibre-Web**:
   ```bash
   pip install calibreweb
   ```

4. **Install optional features**: For additional functionality, refer to the [Dependencies documentation](https://github.com/janeczku/calibre-web/wiki/Dependencies-in-Calibre-Web-Linux-and-Windows).

5. **Start Calibre-Web**:
   ```bash
   cps
   ```

**Note for Raspberry Pi users**: If you encounter installation issues, try upgrading pip and/or installing cargo:
```bash
./venv/bin/python3 -m pip install --upgrade pip
sudo apt install cargo
```

### Important Links

- [Manual installation](https://github.com/janeczku/calibre-web/wiki/Manual-installation)
- [Linux Mint installation](https://github.com/janeczku/calibre-web/wiki/How-To:-Install-Calibre-Web-in-Linux-Mint-19-or-20)
- [Cloud Provider setup](https://github.com/janeczku/calibre-web/wiki/How-To:-Install-Calibre-Web-on-a-Cloud-Provider)

## Quick Start

1. **Access Calibre-Web**: Open your browser and navigate to `http://localhost:8083`

   Or for the OPDS catalog: `http://localhost:8083/opds`

2. **Log in** with default admin credentials:
   - **Username:** `admin`
   - **Password:** `admin123`

   **Important:** Change the default password immediately after first login!

3. **Database Setup**:
   - If you don't have a Calibre database, download a sample:
     ```
     https://github.com/janeczku/calibre-web/raw/master/library/metadata.db
     ```
   - Move it outside the Calibre-Web application folder to avoid overwriting during updates

4. **Configure Calibre Database**: In the admin interface, set the `Location of Calibre database` to the path of the folder containing your Calibre library (where `metadata.db` is located) and click "Save"

5. **Google Drive Integration** (optional): For hosting your Calibre library on Google Drive, refer to the [Google Drive integration guide](https://github.com/janeczku/calibre-web/wiki/G-Drive-Setup#using-google-drive-integration)

6. **Admin Configuration**: Configure your instance via the admin page:
   - [Basic Configuration](https://github.com/janeczku/calibre-web/wiki/Configuration#basic-configuration)
   - [UI Configuration](https://github.com/janeczku/calibre-web/wiki/Configuration#ui-configuration)

## Requirements

- **Python Version**: Python 3.7 or newer
- **Imagemagick**: Required for cover extraction from EPUBs
  - Windows users may also need [Ghostscript](https://ghostscript.com/releases/gsdnld.html) for PDF cover extraction
- **Optional Tools**:
  - **Calibre desktop program**: Recommended for on-the-fly conversion and metadata editing. Set the path to Calibre's converter tool on the setup page
  - **Kepubify tool**: Required for Kobo device support. Download and place the binary in `/opt/kepubify` (Linux) or `C:\Program Files\kepubify` (Windows)

## Storage Backends

Calibre-Web now supports pluggable storage backends, allowing you to choose how and where your eBook library is stored.

### Available Backends

#### Calibre Filesystem (Default)

The traditional storage method using a local Calibre library with `metadata.db` SQLite database and filesystem-based book storage.

**Configuration:**
```bash
# Environment variable
export CALIBRE_WEB_STORAGE_BACKEND=calibre

# Or in Docker
environment:
  - CALIBRE_WEB_STORAGE_BACKEND=calibre
  - CALIBRE_LIBRARY_PATH=/books
```

**Use cases:**
- Traditional Calibre library setup
- Local filesystem storage
- Full compatibility with Calibre desktop application
- No external dependencies

#### EbookProxyDB Backend

Remote storage backend supporting PostgreSQL metadata storage with S3/Ceph object storage for book files.

**Configuration:**
```bash
# Environment variables
export CALIBRE_WEB_STORAGE_BACKEND=ebookproxydb
export EBOOKPROXYDB_API_ENDPOINT=https://api.example.com
export EBOOKPROXYDB_API_KEY=your_api_key_here
export EBOOKPROXYDB_CACHE_TTL=3600
export EBOOKPROXYDB_CACHE_BACKEND=redis
export EBOOKPROXYDB_REDIS_URL=redis://localhost:6379/0
export EBOOKPROXYDB_DOWNLOAD_METHOD=presigned
```

**Use cases:**
- Large-scale deployments
- Cloud-based storage
- Multi-instance deployments
- Centralized library management

**Features:**
- PostgreSQL metadata storage with year-based partitioning
- S3-compatible object storage with bucket sharding
- Redis caching for performance
- Rate limiting and API authentication
- Presigned URL or embedded content downloads

See [CALIBRE_WEB_INTEGRATION.md](CALIBRE_WEB_INTEGRATION.md) for detailed documentation.

## Configuration

### Environment Variables

Calibre-Web supports environment variable configuration for Docker and containerized deployments:

#### Backend Selection

```bash
CALIBRE_WEB_STORAGE_BACKEND=calibre|ebookproxydb
```

#### Calibre Filesystem Backend

```bash
CALIBRE_LIBRARY_PATH=/path/to/calibre/library
```

#### EbookProxyDB Backend

```bash
EBOOKPROXYDB_API_ENDPOINT=https://api.example.com
EBOOKPROXYDB_API_KEY=your_api_key
EBOOKPROXYDB_CACHE_TTL=3600              # Cache TTL in seconds
EBOOKPROXYDB_CACHE_BACKEND=redis         # memory, redis, or sqlite
EBOOKPROXYDB_REDIS_URL=redis://localhost:6379/0
EBOOKPROXYDB_DOWNLOAD_METHOD=presigned   # presigned or stream
```

### Configuration Priority

Configuration is loaded in the following order (highest priority first):

1. **Environment variables** - Override all other settings
2. **Database configuration** - Stored in `app.db`
3. **Default values** - Built-in defaults

This allows flexible deployment with environment-specific configuration while maintaining backward compatibility.

## Docker Images

Pre-built Docker images are available from LinuxServer.io:

### LinuxServer - x64, aarch64

- **Docker Hub**: [linuxserver/calibre-web](https://hub.docker.com/r/linuxserver/calibre-web)
- **GitHub**: [linuxserver/docker-calibre-web](https://github.com/linuxserver/docker-calibre-web)
- **Optional Calibre layer**: [linuxserver/docker-mods](https://github.com/linuxserver/docker-mods/tree/universal-calibre)

#### Including Calibre binaries

To include the Calibre `ebook-convert` binary (x64 only), add the environment variable:

```yaml
environment:
  - DOCKER_MODS=linuxserver/mods:universal-calibre
```

Omit this variable for a lightweight image without conversion capabilities.

#### Path Configuration

When using the LinuxServer image:
- Set **Path to Calibre Binaries** to `/usr/bin`
- Set **Path to Unrar** to `/usr/bin/unrar`

## Troubleshooting

### Common Issues

**Application won't start:**
- Check log files in the `logs` directory for error messages
- Verify Python version is 3.7 or newer
- Ensure all required dependencies are installed

**eBooks fail to load:**
- Verify that the `Location of Calibre database` is correctly set
- Check that the database file (`metadata.db`) is accessible and not corrupted
- Ensure file permissions allow read access to the library directory

**Cover images not displaying:**
- Install Imagemagick for EPUB cover extraction
- Windows users: Install Ghostscript for PDF cover extraction
- Check file permissions on the `cache` directory

**Performance issues:**
- Consider using Redis caching for remote storage backends
- Increase allocated resources (CPU/RAM) for your deployment
- Optimize the Calibre database by removing duplicates
- Clear browser cache regularly

**User login problems:**
- Check user permission settings in the admin interface
- Verify that registration is enabled if allowing public signup
- Check that users are assigned appropriate roles

### Storage Backend Issues

**EbookProxyDB backend not working:**
- Verify API endpoint is accessible
- Check API key is valid and has appropriate permissions
- Review rate limiting headers (X-RateLimit-Remaining)
- Ensure Redis is running if using Redis caching
- Check network connectivity to the API endpoint

**Calibre database compatibility:**
- Ensure the database was created with Calibre 2.85 or newer
- Back up your database before making changes
- Refer to the [Calibre documentation](https://manual.calibre-ebook.com/) for database maintenance

### Support Resources

- [FAQ section](https://github.com/janeczku/calibre-web/wiki/FAQ)
- [Discord community](https://discord.gg/h2VsJ2NEfB)
- [GitHub Issues](https://github.com/janeczku/calibre-web/issues)
- [Wiki documentation](https://github.com/janeczku/calibre-web/wiki)

## Contributor Recognition

We would like to thank all the [contributors](https://github.com/janeczku/calibre-web/graphs/contributors) and maintainers of Calibre-Web for their valuable input and dedication to the project. Your contributions are greatly appreciated.

## Contact

Join us on [Discord](https://discord.gg/h2VsJ2NEfB)

For more information, How To's, and FAQs, please visit the [Wiki](https://github.com/janeczku/calibre-web/wiki)

## Contributing to Calibre-Web

To contribute, please check our [Contributing Guidelines](https://github.com/janeczku/calibre-web/blob/master/CONTRIBUTING.md). We welcome issues, feature requests, and pull requests from the community.

### Reporting Bugs

If you encounter bugs or issues, please report them in the [issues section](https://github.com/janeczku/calibre-web/issues) of the repository. Be sure to include:
- Detailed description of the issue
- Steps to reproduce
- Your environment (OS, Python version, deployment method)
- Relevant log files or error messages

### Feature Requests

We welcome suggestions for new features. Please create a new issue in the repository to discuss your ideas. Include use cases and potential implementation details if possible.

## Additional Resources

- **Documentation**: Comprehensive documentation is available on the [Calibre-Web wiki](https://github.com/janeczku/calibre-web/wiki)
- **Community Contributions**: Explore the [community contributions](https://github.com/janeczku/calibre-web/pulls) to see ongoing work and how you can get involved
- **Storage Backend Development**: See [CONFIGURATION_SYSTEM_SUMMARY.md](CONFIGURATION_SYSTEM_SUMMARY.md) and [CALIBRE_WEB_INTEGRATION.md](CALIBRE_WEB_INTEGRATION.md) for technical details on the storage backend system

---

Thank you for using Calibre-Web! We hope you enjoy managing your eBook library with our tool.
