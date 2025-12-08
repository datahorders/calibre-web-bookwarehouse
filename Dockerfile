# Multi-stage build for Calibre-Web
FROM python:3.11-slim-bookworm AS builder

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libxml2-dev \
    libxslt1-dev \
    zlib1g-dev \
    libldap2-dev \
    libsasl2-dev \
    && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Copy requirements files
COPY requirements.txt optional-requirements.txt ./

# Install Python dependencies
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt && \
    pip install --no-cache-dir -r optional-requirements.txt

# Final stage
FROM python:3.11-slim-bookworm

# Target architecture for multi-arch builds
ARG TARGETARCH

# Install runtime dependencies (without Calibre - installed separately)
RUN apt-get update && apt-get install -y --no-install-recommends \
    imagemagick \
    libmagic1 \
    libxml2 \
    libxslt1.1 \
    zlib1g \
    unrar-free \
    libldap-2.5-0 \
    libsasl2-2 \
    wget \
    ca-certificates \
    xz-utils \
    libopengl0 \
    libegl1 \
    libxcb-cursor0 \
    libxkbcommon0 \
    libglx0 \
    libgl1 \
    && rm -rf /var/lib/apt/lists/*

# Install Calibre from official binaries (avoids QEMU segfault on ARM64)
RUN CALIBRE_VERSION="7.20.0" && \
    if [ "$TARGETARCH" = "arm64" ]; then \
        CALIBRE_ARCH="aarch64"; \
    else \
        CALIBRE_ARCH="x86_64"; \
    fi && \
    wget -q "https://download.calibre-ebook.com/${CALIBRE_VERSION}/calibre-${CALIBRE_VERSION}-${CALIBRE_ARCH}.txz" \
        -O /tmp/calibre.txz && \
    mkdir -p /opt/calibre && \
    tar -xJf /tmp/calibre.txz -C /opt/calibre && \
    ln -s /opt/calibre/ebook-convert /usr/local/bin/ebook-convert && \
    rm /tmp/calibre.txz

# Install Kepubify for Kobo epub conversion (multi-arch)
RUN KEPUBIFY_VERSION="4.0.4" && \
    if [ "$TARGETARCH" = "arm64" ]; then \
        KEPUBIFY_ARCH="arm64"; \
    else \
        KEPUBIFY_ARCH="64bit"; \
    fi && \
    wget -q "https://github.com/pgaskin/kepubify/releases/download/v${KEPUBIFY_VERSION}/kepubify-linux-${KEPUBIFY_ARCH}" \
        -O /usr/local/bin/kepubify && \
    chmod +x /usr/local/bin/kepubify && \
    rm -rf /tmp/*

# Create app user for security
RUN useradd -m -u 1000 -s /bin/bash calibre && \
    mkdir -p /app /config && \
    chown -R calibre:calibre /app /config

# Set working directory
WORKDIR /app

# Copy Python dependencies from builder
COPY --from=builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Copy application code
COPY --chown=calibre:calibre . /app/

# Make entrypoint executable
RUN chmod +x /app/docker-entrypoint.sh

# Switch to non-root user
USER calibre

# Expose port
EXPOSE 8083

# Set environment variables
# CALIBRE_CONFIG_DIR: Directory for app.db, gdrive.db, and other config files
# Mount this directory as a volume to persist data
ENV CALIBRE_PORT=8083 \
    CALIBRE_CONFIG_DIR=/config

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8083').read()" || exit 1

# Run the application via entrypoint
ENTRYPOINT ["/app/docker-entrypoint.sh"]
CMD []
