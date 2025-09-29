# Changelog

All notable changes to the logs.gw.lo OpenTelemetry platform will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.2.0] - 2025-09-29

### Added
- **Ultra-smooth SSD temperature chart smoothing** with multi-stage algorithm
  - Weighted moving average with adaptive window sizing (10-30 points)
  - Exponential smoothing with alpha factor 0.1 for trend following
  - Ultra-high chart tension (0.8) for Bézier curve smoothing
  - Applied to both overview charts (`/metrics`) and individual SSD pages (`/ssd/<hostname>/<device>`)
- **Nginx reverse proxy configuration** for production deployment
  - Port 80 access via nginx proxy to Flask app on port 8080
  - Clean URL structure without port numbers
- **Individual SSD monitoring pages** at `/ssd/<hostname>/<device>`
  - Detailed SMART data visualization
  - Historical temperature statistics (daily/weekly/monthly)
  - Real-time health monitoring with spare capacity tracking
- **Comprehensive documentation** updates
  - Complete project structure documentation in README.md
  - Technical implementation details and chart smoothing algorithms
  - Developer guidance in CLAUDE.md with deployment workflows

### Fixed
- **Temperature chart "up and down" jagged display** caused by volatile SSD sensor data
  - Problem: 10°C+ temperature fluctuations (48°C → 55°C → 53°C) creating jagged charts
  - Solution: Multi-stage smoothing pipeline eliminating visual noise while preserving accuracy
- **Data mixing in ClickHouse queries** causing sparse temperature/wear data
  - Implemented proper metric separation with conditional aggregation
  - Clean data structure with temperature and wear as separate records

### Changed
- **Chart styling improvements**
  - Increased line tension from 0.1/0.4 to 0.8 for ultra-smooth curves
  - Reduced point radius to 1px for cleaner appearance
  - Enhanced hover interactions with 4px hover radius
- **API endpoint optimization**
  - Improved ClickHouse query performance for SSD timeseries data
  - Better error handling and null value management

### Technical Details
- **Files Modified**:
  - `logs-dashboard/static/js/metrics.js`: 20-point weighted moving average
  - `logs-dashboard/templates/ssd_detail.html`: Multi-stage smoothing with exponential filtering
  - `logs-dashboard/app.py`: Improved ClickHouse queries for metric separation
- **Database Schema**: Optimized `otel_metrics` table queries for SSD data
- **Performance**: Real-time smoothing algorithms optimized for 30-second refresh cycles

## [1.1.0] - 2025-09-XX

### Added
- Initial SSD metrics monitoring dashboard
- Basic temperature and wear level tracking
- ClickHouse OpenTelemetry integration

### Fixed
- Basic chart rendering for SSD metrics
- Database connectivity for metrics collection

## [1.0.0] - 2025-09-XX

### Added
- Initial OpenTelemetry ClickHouse platform
- Basic log, trace, and metrics collection
- Web dashboard foundation
- ClickHouse database schema with `otel_traces`, `otel_metrics`, `otel_logs` tables

[1.2.0]: https://github.com/logs-gw-lo/platform/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/logs-gw-lo/platform/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/logs-gw-lo/platform/releases/tag/v1.0.0