# Docker Deployment Guide

## Overview

The document-splitting-service is containerized using Docker with multi-stage builds for optimal image size and security.

**Image Size**: 713MB
**Base**: Python 3.11-slim (Debian)
**Architecture**: Multi-stage build (builder + runtime)

## Quick Start

### 1. Build the Image

```bash
docker build -t document-splitting-service:latest .
```

### 2. Run with Local Filesystem (Default)

```bash
# Create input/output directories
mkdir -p input output logs

# Run container
docker run -d \
  --name document-splitting-service \
  -p 8000:8000 \
  -v $(pwd)/input:/app/input \
  -v $(pwd)/output:/app/output \
  -v $(pwd)/logs:/app/logs \
  -e MISTRAL_API_KEY=your_key_here \
  document-splitting-service:latest
```

### 3. Run with WebDAV/Nextcloud

```bash
docker run -d \
  --name document-splitting-service \
  -p 8000:8000 \
  -v $(pwd)/logs:/app/logs \
  -e FILESYSTEM_TYPE=webdav \
  -e WEBDAV_URL=https://nextcloud.example.com/remote.php/dav \
  -e WEBDAV_USERNAME=your_username \
  -e WEBDAV_PASSWORD=your_password \
  -e WEBDAV_PATH=/files/Documents \
  -e MISTRAL_API_KEY=your_key_here \
  document-splitting-service:latest
```

## Using Docker Compose

### Local Filesystem Mode

```bash
# Copy environment file
cp .env.example .env
# Edit .env with your settings
nano .env

# Start service
docker-compose up -d

# View logs
docker-compose logs -f

# Stop service
docker-compose down
```

### WebDAV/Nextcloud Mode

```bash
# Edit .env with WebDAV credentials
nano .env

# Start with WebDAV override
docker-compose -f docker-compose.yml -f docker-compose.webdav.yml up -d

# View logs
docker-compose -f docker-compose.yml -f docker-compose.webdav.yml logs -f

# Stop service
docker-compose -f docker-compose.yml -f docker-compose.webdav.yml down
```

## Environment Variables

### Required

- `MISTRAL_API_KEY` or `OLLAMA_BASE_URL` - LLM provider credentials

### LLM Provider Configuration

- `LLM_PROVIDER` - Provider type: `mistral-annotations`, `ollama` (default: `mistral-annotations`)
- `MISTRAL_API_KEY` - Mistral API key (required for Mistral)
- `OLLAMA_BASE_URL` - Ollama server URL (default: `http://host.docker.internal:11434`)

### Filesystem Configuration

- `FILESYSTEM_TYPE` - Storage backend: `local`, `webdav` (default: `local`)
- `LOCAL_INPUT_DIR` - Local input directory (default: `/app/input`)
- `LOCAL_OUTPUT_DIR` - Local output directory (default: `/app/output`)

### WebDAV Configuration (for `FILESYSTEM_TYPE=webdav`)

- `WEBDAV_URL` - WebDAV server URL (e.g., `https://nextcloud.example.com/remote.php/dav`)
- `WEBDAV_USERNAME` - WebDAV username
- `WEBDAV_PASSWORD` - WebDAV password
- `WEBDAV_PATH` - WebDAV base path (default: `/files/Documents`)
- `WEBDAV_VERIFY_SSL` - Verify SSL certificates (default: `true`)

### Agent Configuration

- `AGENT_BOUNDARY_DETECTION_ENABLED` - Enable boundary detection (default: `true`)
- `AGENT_BOUNDARY_DETECTION_CONFIDENCE_THRESHOLD` - Confidence threshold (default: `0.90`)
- `AGENT_REGISTER_DETECTION_ENABLED` - Enable register detection (default: `true`)

### Strategy Configuration (Cost Optimization)

- `STRATEGY_VISION_ENABLED` - Enable LLM vision strategy (default: `true`)
- `STRATEGY_BARCODE_ENABLED` - Enable barcode detection (default: `true`)
- `STRATEGY_BLANK_PAGE_ENABLED` - Enable blank page detection (default: `true`)
- `STRATEGY_BLANK_PAGE_THRESHOLD` - Blank page threshold (default: `0.05`)
- `STRATEGY_DIMENSION_ENABLED` - Enable dimension detection (default: `true`)
- `STRATEGY_DIMENSION_THRESHOLD` - Dimension change threshold (default: `1.5`)

### Logging

- `LOG_LEVEL` - Logging level: `DEBUG`, `INFO`, `WARNING`, `ERROR` (default: `INFO`)
- `LOG_FORMAT` - Log format: `json`, `text` (default: `json`)

## Health Check

The container includes a built-in health check that runs every 30 seconds:

```bash
# Check container health status
docker inspect --format='{{.State.Health.Status}}' document-splitting-service

# View health check logs
docker inspect --format='{{json .State.Health}}' document-splitting-service | jq
```

## API Endpoints

Once running, the service exposes the following endpoints:

- **Health Check**: `GET http://localhost:8000/health`
- **Service Info**: `GET http://localhost:8000/`
- **Split Documents**: `POST http://localhost:8000/api/v1/split`
- **API Documentation**: `http://localhost:8000/docs` (Swagger UI)
- **API Schema**: `http://localhost:8000/redoc` (ReDoc)

### Test the Health Endpoint

```bash
curl http://localhost:8000/health
```

Expected response:

```json
{
  "status": "healthy",
  "version": "0.1.0",
  "providers": {
    "mistral": "configured",
    "openai": "not_configured",
    "ollama": "not_configured",
    "lmstudio": "not_configured"
  },
  "filesystem": "local"
}
```

### Split Documents Example

```bash
curl -X POST http://localhost:8000/api/v1/split \
  -H "Content-Type: application/json" \
  -d '{
    "batch_id": "BK0005",
    "input_path": "test/batch",
    "pattern": "*.tif"
  }'
```

## Container Management

### View Logs

```bash
# Real-time logs
docker logs -f document-splitting-service

# Last 100 lines
docker logs --tail 100 document-splitting-service
```

### Stop Container

```bash
docker stop document-splitting-service
docker rm document-splitting-service
```

### Restart Container

```bash
docker restart document-splitting-service
```

### Enter Container Shell

```bash
docker exec -it document-splitting-service /bin/bash
```

## Cost Optimization Strategies

### Strategy 1: Production (Cloud LLM - High Accuracy)

```bash
docker run -d \
  -p 8000:8000 \
  -e LLM_PROVIDER=mistral-annotations \
  -e MISTRAL_API_KEY=your_key \
  -e STRATEGY_VISION_ENABLED=true \
  -e STRATEGY_BARCODE_ENABLED=true \
  -e STRATEGY_BLANK_PAGE_ENABLED=true \
  document-splitting-service:latest
```

**Cost**: ~$3 per 1,000 pages
**Accuracy**: 99.3%+

### Strategy 2: Development (Local LLM - Free)

```bash
# Start Ollama first: ollama serve
# Pull model: ollama pull llava

docker run -d \
  -p 8000:8000 \
  -e LLM_PROVIDER=ollama \
  -e OLLAMA_BASE_URL=http://host.docker.internal:11434 \
  -e STRATEGY_VISION_ENABLED=true \
  document-splitting-service:latest
```

**Cost**: $0 (free local)
**Accuracy**: ~85%

### Strategy 3: Cost-Optimized (Hybrid)

```bash
docker run -d \
  -p 8000:8000 \
  -e LLM_PROVIDER=mistral-annotations \
  -e MISTRAL_API_KEY=your_key \
  -e STRATEGY_VISION_ENABLED=false \
  -e STRATEGY_BARCODE_ENABLED=true \
  -e STRATEGY_BLANK_PAGE_ENABLED=true \
  -e STRATEGY_DIMENSION_ENABLED=true \
  document-splitting-service:latest
```

**Cost**: ~$3 per 1,000 pages (only boundary detection uses Mistral)
**Accuracy**: ~95%

## Security Best Practices

1. **Non-Root User**: Container runs as `appuser` (UID 1000)
2. **Secret Management**: Use environment files, not hardcoded values
3. **SSL Verification**: Always use `WEBDAV_VERIFY_SSL=true` in production
4. **Network Isolation**: Use Docker networks for multi-container setups
5. **Read-Only Mounts**: Mount source code as read-only (`:ro`)

## Troubleshooting

### Container Won't Start

```bash
# Check container logs
docker logs document-splitting-service

# Common issues:
# - Missing MISTRAL_API_KEY (if using Mistral)
# - Invalid WebDAV credentials (if using WebDAV)
# - Port 8000 already in use
```

### Health Check Failing

```bash
# Check health status
docker inspect document-splitting-service | jq '.[0].State.Health'

# Common causes:
# - Service still starting (wait 40s)
# - Invalid configuration
# - Port conflict
```

### Permission Denied Errors

```bash
# Ensure directories are writable
chmod 755 input output logs

# Or run with current user UID
docker run --user $(id -u):$(id -g) ...
```

### WebDAV Connection Issues

```bash
# Test WebDAV connectivity
docker exec -it document-splitting-service python -c "
from document_splitting_service.filesystem import create_filesystem
from document_splitting_service.config import SplittingConfig
config = SplittingConfig()
fs = create_filesystem(config)
print('Connected successfully')
"
```

## Production Deployment

### Using Kubernetes

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: document-splitting-service
spec:
  replicas: 3
  selector:
    matchLabels:
      app: document-splitting-service
  template:
    metadata:
      labels:
        app: document-splitting-service
    spec:
      containers:
      - name: document-splitting-service
        image: document-splitting-service:latest
        ports:
        - containerPort: 8000
        env:
        - name: MISTRAL_API_KEY
          valueFrom:
            secretKeyRef:
              name: mistral-credentials
              key: api-key
        - name: FILESYSTEM_TYPE
          value: "webdav"
        - name: WEBDAV_URL
          valueFrom:
            configMapKeyRef:
              name: webdav-config
              key: url
        livenessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 40
          periodSeconds: 30
        readinessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 10
          periodSeconds: 10
```

### Using Docker Swarm

```bash
# Initialize swarm
docker swarm init

# Create secret
echo "your_mistral_key" | docker secret create mistral_api_key -

# Deploy stack
docker stack deploy -c docker-compose.yml document-splitting
```

## Monitoring

### Prometheus Metrics (Future)

```yaml
# Add to docker-compose.yml
services:
  prometheus:
    image: prom/prometheus
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml
    ports:
      - "9090:9090"
```

### Grafana Dashboard (Future)

```yaml
services:
  grafana:
    image: grafana/grafana
    ports:
      - "3000:3000"
    environment:
      - GF_SECURITY_ADMIN_PASSWORD=admin
```

## Additional Resources

- **API Documentation**: <http://localhost:8000/docs>
- **GitHub**: <https://github.com/yourusername/document-splitting-service>
- **Support**: Create an issue on GitHub
