# Docker Deployment Guide for Calibre-Web

This guide provides instructions for deploying Calibre-Web using Docker and Docker Compose.

## Quick Start

### Using Docker Compose (Recommended)

1. **Clone the repository** (if not already done):
   ```bash
   git clone <repository-url>
   cd calibre-web
   ```

2. **Create necessary directories**:
   ```bash
   mkdir -p config books
   ```

3. **Start the application**:
   ```bash
   docker compose up -d
   ```

4. **Access Calibre-Web**:
   Open your browser and navigate to `http://localhost:8083`

   Default credentials:
   - Username: `admin`
   - Password: `admin123`

5. **Configure your Calibre library**:
   - In the admin interface, set the "Location of Calibre database" to `/books`
   - Place your Calibre library (containing `metadata.db`) in the `./books` directory

### Using Docker Run

```bash
docker run -d \
  --name calibre-web \
  -p 8083:8083 \
  -v $(pwd)/config:/config \
  -v $(pwd)/books:/books \
  -e CALIBRE_PORT=8083 \
  -e CALIBRE_CONFIG_DIR=/config \
  -e CALIBRE_DBPATH=/books \
  calibre-web:latest
```

## Building the Image

### Build locally:
```bash
docker build -t calibre-web:latest .
```

### Build with Docker Compose:
```bash
docker compose build
```

## GitLab Container Registry

This project is configured to automatically build and push Docker images to the GitLab Container Registry via GitLab CI/CD.

### Pulling from GitLab Registry

```bash
# Login to GitLab Container Registry
docker login registry.gitlab.com

# Pull the image
docker pull $CI_REGISTRY/$CI_PROJECT_PATH:latest

# Or pull a specific version
docker pull $CI_REGISTRY/$CI_PROJECT_PATH:v1.0.0
```

### Available Tags

- `latest` - Latest build from master/main branch
- `<branch-name>` - Latest build from specific branch
- `<commit-sha>` - Specific commit build

## Configuration

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `CALIBRE_PORT` | `8083` | Port the application listens on |
| `CALIBRE_CONFIG_DIR` | `/config` | Directory for configuration files |
| `CALIBRE_DBPATH` | `/books` | Directory for Calibre library |
| `TZ` | `UTC` | Timezone for the container |

### Volume Mounts

| Host Path | Container Path | Description |
|-----------|----------------|-------------|
| `./config` | `/config` | Application configuration and database |
| `./books` | `/books` | Calibre library with books and metadata |

## Management Commands

### View logs:
```bash
docker compose logs -f calibre-web
```

### Stop the application:
```bash
docker compose stop
```

### Restart the application:
```bash
docker compose restart
```

### Remove containers and volumes:
```bash
docker compose down -v
```

### Update to latest version:
```bash
docker compose pull
docker compose up -d
```

## Health Check

The container includes a health check that verifies the application is responding on port 8083.

Check container health:
```bash
docker ps
# Look for "(healthy)" in the STATUS column
```

## Troubleshooting

### Container won't start
- Check logs: `docker compose logs calibre-web`
- Verify volumes exist and have correct permissions
- Ensure port 8083 is not already in use

### Permission issues
The application runs as user `calibre` (UID 1000). Ensure mounted volumes have appropriate permissions:
```bash
chown -R 1000:1000 ./config ./books
```

### Database connection issues
- Ensure `metadata.db` exists in the mounted books directory
- Verify the database path is set to `/books` in the admin interface

## Security Notes

- The container runs as a non-root user (UID 1000)
- Change default admin password immediately after first login
- Consider using a reverse proxy (nginx, traefik) for SSL/TLS termination
- Keep the image updated for security patches

## Multi-Architecture Support

The current Dockerfile is built for x86_64 architecture. For ARM support (e.g., Raspberry Pi), you may need to adjust the base image or use multi-arch builds.

## Advanced Configuration

### Using with Reverse Proxy (nginx example)

```nginx
server {
    listen 80;
    server_name calibre.example.com;

    location / {
        proxy_pass http://localhost:8083;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

### Customizing the Build

Edit the `Dockerfile` to:
- Add additional dependencies
- Change Python version
- Include Calibre binaries for conversion support
- Add custom configurations

### Production Deployment Checklist

- [ ] Change default admin credentials
- [ ] Set up SSL/TLS with reverse proxy
- [ ] Configure regular backups of `/config` volume
- [ ] Set up monitoring and alerting
- [ ] Review and configure security settings
- [ ] Set appropriate resource limits in docker-compose.yml
- [ ] Configure log rotation
- [ ] Test backup restoration procedure

## Support

For issues and questions:
- Check the main [README.md](README.md)
- Visit the [Wiki](https://github.com/janeczku/calibre-web/wiki)
- Join the [Discord community](https://discord.gg/h2VsJ2NEfB)
