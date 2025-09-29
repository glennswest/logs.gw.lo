# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This repository contains a comprehensive OpenTelemetry observability platform built on ClickHouse, running at logs.gw.lo. The system includes:

- **ClickHouse Server**: High-performance columnar database for analytics
- **OpenTelemetry Collector**: Telemetry data collection and processing
- **Web Dashboard**: Real-time Flask-based dashboard with SSD monitoring
- **Database Schema**: Structured tables for traces, metrics, and logs

## Technology Stack

- **Backend**: Python Flask application (`logs-dashboard/`)
- **Database**: ClickHouse with OpenTelemetry schema
- **Frontend**: Bootstrap 5 with Chart.js for visualizations
- **Web Server**: Nginx reverse proxy (port 80) to Flask app (port 8080)
- **Services**: Systemd managed services (`logs-dashboard.service`)

## Development Setup

### Python Flask Application
- **Location**: `logs-dashboard/`
- **Virtual Environment**: `/opt/logs-dashboard/venv/`
- **Requirements**: Python dependencies for Flask, ClickHouse client
- **Entry Point**: `run.py`

### Key Files
- `logs-dashboard/app.py`: Main Flask application with API endpoints
- `logs-dashboard/templates/`: Jinja2 HTML templates
- `logs-dashboard/static/`: CSS, JavaScript, and assets
- `logs-dashboard/static/js/metrics.js`: Advanced chart rendering with smoothing algorithms

### Services
```bash
# Dashboard service management
sudo systemctl start|stop|restart|status logs-dashboard

# ClickHouse database
sudo systemctl start|stop|restart|status clickhouse-server

# OpenTelemetry collector
sudo systemctl start|stop|restart|status otelcol
```

## Architecture Notes

### Multi-tier Architecture
1. **Data Layer**: ClickHouse with `otel_traces`, `otel_metrics`, `otel_logs` tables
2. **API Layer**: Flask REST API with endpoints for statistics and real-time data
3. **Presentation Layer**: Bootstrap 5 web interface with Chart.js visualizations
4. **Proxy Layer**: Nginx reverse proxy for production deployment

### SSD Monitoring System
- **Multi-device monitoring**: Temperature, wear levels, SMART data
- **Advanced chart smoothing**: Multi-stage algorithms for temperature visualization
- **Individual device pages**: Detailed analytics per SSD drive
- **Real-time updates**: Auto-refresh every 30 seconds

## Database Schema

### Primary Tables
- `otel_traces`: Distributed tracing data
- `otel_metrics`: Time-series metrics (including SSD data)
- `otel_logs`: Structured log data
- `otel_spans`: ClickHouse internal span data

### SSD Metrics
SSD data is stored in `otel_metrics` table with specific metric names:
- `ssd.temperature`: Temperature readings in Celsius
- `ssd.wear_leveling`: Wear level percentages
- `ssd.power_on_hours`: Cumulative power-on time

## Chart Smoothing Algorithms

The SSD temperature charts implement sophisticated smoothing to handle volatile temperature data:

### Multi-stage Smoothing Process
1. **Weighted Moving Average**: 10-30 point adaptive window
2. **Exponential Smoothing**: Alpha factor 0.1 for trend smoothing
3. **High Tension Curves**: 0.8 tension for ultra-smooth rendering

### Implementation Details
- **Individual SSD Pages**: `templates/ssd_detail.html` - Ultra-smooth multi-stage algorithm
- **Overview Charts**: `static/js/metrics.js` - 20-point weighted moving average
- **Real-time Processing**: Smoothing applied dynamically to live data

## API Endpoints

### Core APIs
- `GET /api/health`: System health check
- `GET /api/stats`: Overall statistics dashboard
- `GET /api/logs/recent`: Recent log entries
- `GET /api/traces/recent`: Recent trace data

### SSD-specific APIs
- `GET /api/metrics/ssd`: All SSD metrics summary
- `GET /api/metrics/ssd/timeseries`: Temperature/wear time series data
- `GET /api/ssd/<hostname>/<device>`: Individual SSD details
- `GET /ssd/<hostname>/<device>`: Individual SSD dashboard page

## Development Guidelines

### Chart Updates
When modifying temperature charts:
1. Test smoothing algorithms with volatile data (10°C+ fluctuations)
2. Ensure both overview and individual pages are updated
3. Verify multi-stage smoothing parameters (window size, alpha factor, tension)
4. Check responsive design on different screen sizes

### Data Processing
- ClickHouse queries should use proper metric separation (temperature vs wear)
- Implement conditional aggregation for clean data structure
- Consider time-based partitioning for performance

### Deployment
- Deploy Flask templates and static files to `/opt/logs-dashboard/`
- Restart `logs-dashboard.service` after template changes
- Test both port 80 (nginx) and port 8080 (direct) access
- Verify API endpoints return proper JSON structure

## Testing

### Manual Testing
```bash
# Test health endpoints
curl http://logs.gw.lo/api/health

# Test SSD APIs
curl http://logs.gw.lo/api/metrics/ssd
curl http://logs.gw.lo/api/ssd/pve.gw.lo/nvme0n1

# Test individual SSD pages
curl http://logs.gw.lo/ssd/pve.gw.lo/nvme0n1
```

### Chart Validation
- Load individual SSD pages and verify smooth temperature curves
- Check that charts update automatically every 30 seconds
- Verify multi-device overview charts show separate lines per device
- Test responsive behavior on mobile devices

## Common Issues and Solutions

### Temperature Chart "Up/Down" Pattern
**Cause**: Volatile SSD temperature data (48°C → 55°C fluctuations)
**Solution**: Applied multi-stage smoothing with exponential filtering

### Template Caching
**Cause**: Flask template caching preventing updates
**Solution**: Restart `logs-dashboard.service` after template modifications

### Chart Not Updating
**Cause**: JavaScript errors or API endpoint issues
**Solution**: Check browser console, verify API endpoints return valid JSON

## Production Deployment

The system is deployed on logs.gw.lo with:
- **Web Access**: `http://logs.gw.lo/` (port 80 via nginx)
- **Direct Access**: `http://logs.gw.lo:8080` (Flask development server)
- **Service Management**: Systemd with auto-restart capabilities
- **Data Persistence**: ClickHouse with monthly partitioning

## Version Management and Git Workflow

### Semantic Versioning
This project follows [Semantic Versioning 2.0.0](https://semver.org/):
- **MAJOR** (X.y.z): Incompatible API changes
- **MINOR** (x.Y.z): New features, backward-compatible
- **PATCH** (x.y.Z): Bug fixes, backward-compatible

### Version Tracking System
- **VERSION file**: Current version stored in repository root
- **Flask integration**: `get_version()` function reads VERSION file and git information
- **API endpoint**: `GET /api/version` returns version and git commit details
- **Dashboard display**: Version shown in footer with commit hash
- **Health check**: Version included in `GET /api/health` response

### Required Git Workflow
When making ANY changes to this project, you MUST follow this workflow:

#### 1. Commit Message Format
Use conventional commits format:
```
<type>[optional scope]: <description>

[optional body]

[optional footer(s)]
```

**Commit Types**:
- `feat`: New features (bumps MINOR version)
- `fix`: Bug fixes (bumps PATCH version)
- `docs`: Documentation changes
- `style`: Code style changes
- `refactor`: Code refactoring
- `test`: Adding or modifying tests
- `chore`: Build process, dependency updates
- `BREAKING CHANGE`: Incompatible changes (bumps MAJOR version)

#### 2. Documentation Updates (REQUIRED)
**ALWAYS update README.md** when making significant changes:
- Update "Recent Improvements" section with fixes/features
- Document technical implementation changes
- Add new API endpoints if created
- Update troubleshooting section for resolved issues

#### 3. Version Management Process
For ANY significant change:
1. **Update VERSION file** according to semantic versioning
2. **Update CHANGELOG.md** with detailed release notes
3. **Commit version changes**: `git commit -m "chore: bump version to X.Y.Z"`
4. **Create git tag**: `git tag -a vX.Y.Z -m "Release vX.Y.Z: Description"`
5. **Push with tags**: `git push origin main --tags`

#### 4. Deployment Process
After version updates:
```bash
# Deploy files to production
scp logs-dashboard/app.py root@logs.gw.lo:/opt/logs-dashboard/
scp logs-dashboard/templates/*.html root@logs.gw.lo:/opt/logs-dashboard/templates/
scp logs-dashboard/static/js/*.js root@logs.gw.lo:/opt/logs-dashboard/static/js/

# Restart service
ssh root@logs.gw.lo "systemctl restart logs-dashboard"

# Verify deployment
curl http://logs.gw.lo/api/version
```

### Documentation Standards
- **CHANGELOG.md**: Must include technical details, file locations, and algorithm changes
- **README.md**: Must document all major features and recent improvements
- **CLAUDE.md**: Keep updated with workflow changes and architectural updates

### Version History Integration
The Flask application automatically provides version tracking via:
- `/api/version` endpoint with git commit details
- Dashboard footer with version display
- Health check includes version information
- Deployment verification through version API

**CRITICAL**: Never deploy changes without proper version tracking and documentation updates. This ensures all changes are traceable and the production system remains maintainable.

## Performance Considerations

- Chart smoothing algorithms are optimized for real-time rendering
- ClickHouse queries use time-based filtering and indexing
- Auto-refresh intervals balanced for responsiveness vs server load
- Nginx caching for static assets (CSS, JS, images)