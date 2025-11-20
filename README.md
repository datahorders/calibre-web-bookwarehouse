# Calibre-Web

Calibre-Web is a web app that offers a clean and intuitive interface for browsing, reading, and downloading eBooks using a valid [Calibre](https://calibre-ebook.com) database.

[![Discord](https://img.shields.io/discord/838810113564344381?label=Discord&logo=discord&style=flat-square)](https://discord.gg/h2VsJ2NEfB)

<details>
<summary><strong>Table of Contents</strong> (click to expand)</summary>

1. [About](#calibre-web)
2. [Features](#features)
3. [Installation](#installation)
   - [Docker Deployment](#docker-deployment)
   - [Quick Start](#quick-start)
4. [Storage Backends](#storage-backends)
5. [Configuration](#configuration)
6. [Development](#development)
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
- **BookWarehouse API integration for cloud-based ebook libraries**
- **Pluggable storage backends** for flexible deployment options

## Installation

### Docker Deployment

Calibre-Web is deployed using Docker with our GitLab registry image.

#### Using Docker Compose

Create a `docker-compose.yml` file:

```yaml
services:
  calibre-web:
    image: gitlab-container.zenterprise.org/zendrive-users/calibre-web:latest
    container_name: calibre-web
    restart: unless-stopped
    ports:
      - "8083:8083"
    volumes:
      - ./config:/config
    environment:
      - CALIBRE_PORT=8083
      - CALIBRE_CONFIG_DIR=/config
      - TZ=UTC
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8083').read()"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 40s
```

Start the container:

```bash
docker compose up -d
```

Access Calibre-Web at `http://localhost:8083`

**Default credentials:**
- Username: `admin`
- Password: `admin123`

## Quick Start

1. **Access Calibre-Web**: Open your browser and navigate to `http://localhost:8083`

   Or for the OPDS catalog: `http://localhost:8083/opds`

2. **Log in** with default admin credentials:
   - **Username:** `admin`
   - **Password:** `admin123`

   **Important:** Change the default password immediately after first login!

3. **Configure Storage Backend**: In the admin interface, configure your storage backend:
   - For local Calibre library: Set the `Location of Calibre database` to the path containing your `metadata.db`
   - For BookWarehouse API: Configure the API endpoint in the admin settings

4. **Admin Configuration**: Configure your instance via the admin page for user management, UI customization, and advanced settings

## Storage Backends

Calibre-Web supports pluggable storage backends, allowing you to choose how and where your eBook library is stored.

### Available Backends

#### Calibre Filesystem (Default)

The traditional storage method using a local Calibre library with `metadata.db` SQLite database and filesystem-based book storage.

**Use cases:**
- Traditional Calibre library setup
- Local filesystem storage
- Full compatibility with Calibre desktop application

#### BookWarehouse API Backend

Remote storage backend that connects to the BookWarehouse API for cloud-based ebook library management.

**Configuration:**
The BookWarehouse API endpoint is configured through the web UI after first login. Navigate to Admin > Basic Configuration to set up the API connection.

**Use cases:**
- Large-scale deployments
- Cloud-based storage
- Multi-instance deployments
- Centralized library management

**Features:**
- Cloud-based metadata and file storage
- Redis caching for performance
- Presigned URL downloads
- Scalable architecture

See [CALIBRE_WEB_INTEGRATION.md](CALIBRE_WEB_INTEGRATION.md) for detailed documentation.

## Configuration

Calibre-Web is configured primarily through the web UI after deployment.

### Web UI Configuration

After first login, access the admin interface to configure:

- **Basic Configuration**: Database location, server settings, storage backend
- **UI Configuration**: Interface customization, default views
- **User Management**: User permissions, registration settings
- **Email Settings**: SMTP configuration for sending books to devices

### Environment Variables

The Docker container supports these environment variables:

```bash
CALIBRE_PORT=8083              # Server port
CALIBRE_CONFIG_DIR=/config     # Configuration directory
TZ=UTC                         # Timezone
```

## Development

For developers who want to build and run Calibre-Web locally:

### Building from Source

```bash
docker compose -f docker-compose-build.yml build
docker compose -f docker-compose-build.yml up -d
```

This will build the image from the local Dockerfile and start the development container.

### Development Resources

- See [CALIBRE_WEB_INTEGRATION.md](CALIBRE_WEB_INTEGRATION.md) for storage backend integration details
- See [CONFIGURATION_SYSTEM_SUMMARY.md](CONFIGURATION_SYSTEM_SUMMARY.md) for configuration system architecture

## Troubleshooting

### Common Issues

**Container won't start:**
- Check container logs: `docker compose logs calibre-web`
- Verify the config volume is writable
- Ensure port 8083 is not in use

**eBooks fail to load:**
- Verify that the `Location of Calibre database` is correctly set
- Check that the database file (`metadata.db`) is accessible and not corrupted
- Ensure file permissions allow read access to the library directory

**Cover images not displaying:**
- Check file permissions on the config directory
- Clear browser cache

**Performance issues:**
- Consider using Redis caching for the BookWarehouse API backend
- Increase allocated resources (CPU/RAM) for your deployment
- Clear browser cache regularly

### Storage Backend Issues

**BookWarehouse API backend not working:**
- Verify API endpoint is accessible from the container
- Check API configuration in admin settings
- Review container logs for connection errors
- Ensure network connectivity to the API endpoint

**Calibre database compatibility:**
- Ensure the database was created with Calibre 2.85 or newer
- Back up your database before making changes
- Refer to the [Calibre documentation](https://manual.calibre-ebook.com/) for database maintenance

### Support Resources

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
- Your environment (deployment method, Docker version)
- Container logs or error messages

### Feature Requests

We welcome suggestions for new features. Please create a new issue in the repository to discuss your ideas. Include use cases and potential implementation details if possible.

---

Thank you for using Calibre-Web! We hope you enjoy managing your eBook library with our tool.
