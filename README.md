# logs.gw.lo - OpenTelemetry ClickHouse Integration

A comprehensive observability platform built on ClickHouse with full OpenTelemetry integration for collecting, storing, and analyzing traces, metrics, and logs.

## 🏗️ Architecture Overview

This project provides a complete observability stack running on `logs.gw.lo`:

- **ClickHouse Server** - High-performance columnar database optimized for analytics
- **OpenTelemetry Collector** - Vendor-neutral telemetry data collection and processing
- **Database Schema** - Structured tables for traces, metrics, and logs
- **External Access** - Configured for remote connections and data ingestion

## 📁 Project Structure

```
logs.gw.lo/
├── README.md                           # This documentation
├── CLAUDE.md                           # Development guidance for Claude Code
├── logs-dashboard/                     # Web dashboard application
│   ├── app.py                         # Main Flask application
│   ├── run.py                         # Application entry point
│   ├── requirements.txt               # Python dependencies
│   ├── templates/                     # Jinja2 HTML templates
│   │   ├── index.html                # Main dashboard
│   │   ├── metrics.html              # System metrics page
│   │   └── ssd_detail.html           # Individual SSD analytics
│   ├── static/                        # Frontend assets
│   │   ├── css/
│   │   │   └── dashboard.css         # Custom styling
│   │   └── js/
│   │       └── metrics.js            # Chart rendering with smoothing algorithms
│   └── systemd/
│       └── logs-dashboard.service    # Systemd service configuration
├── database/                          # Database schema and setup
│   ├── schema.sql                    # ClickHouse table definitions
│   └── init-scripts/                 # Database initialization
├── config/                            # Configuration files
│   ├── nginx/                        # Nginx reverse proxy config
│   ├── clickhouse/                   # ClickHouse server config
│   └── otelcol/                      # OpenTelemetry Collector config
└── docs/                              # Additional documentation
    ├── api.md                        # API endpoint documentation
    ├── deployment.md                 # Production deployment guide
    └── troubleshooting.md            # Common issues and solutions
```

## 📊 Components

### ClickHouse Server
- **Version**: 25.8.5.17
- **Host**: logs.gw.lo
- **Database**: `logs_db`
- **Authentication**: username `default`, password `clickhouse`

#### Available Ports
- **8123**: HTTP interface for queries and data ingestion
- **9000**: Native TCP interface for high-performance clients
- **9004**: MySQL compatibility layer
- **9005**: PostgreSQL compatibility layer
- **9009**: Inter-server communication

### OpenTelemetry Collector
- **Version**: 0.108.1
- **Configuration**: `/etc/otelcol/config.yaml`
- **Service**: `otelcol.service` (systemd managed)

#### Telemetry Ingestion Endpoints
- **OTLP gRPC**: `logs.gw.lo:4317`
- **OTLP HTTP**: `logs.gw.lo:4318`
- **Jaeger gRPC**: `logs.gw.lo:14250`
- **Jaeger HTTP**: `logs.gw.lo:14268`
- **Collector Metrics**: `logs.gw.lo:8888`

## 🗃️ Database Schema

### OpenTelemetry Tables

#### `otel_traces`
Stores distributed tracing data with full span context and relationships.

```sql
CREATE TABLE otel_traces (
    trace_id String,
    span_id String,
    parent_span_id String,
    operation_name String,
    start_time DateTime64(9),
    finish_time DateTime64(9),
    duration_us UInt64,
    tags Map(String, String),
    logs Array(Tuple(timestamp DateTime64(9), fields Map(String, String))),
    status_code Int8,
    status_message String,
    service_name String,
    resource_attributes Map(String, String)
) ENGINE = MergeTree()
PARTITION BY toYYYYMM(finish_time)
ORDER BY (finish_time, trace_id, span_id);
```

#### `otel_metrics`
Time-series metrics data with full dimensional metadata.

```sql
CREATE TABLE otel_metrics (
    metric_name String,
    timestamp DateTime64(9),
    value Float64,
    unit String,
    attributes Map(String, String),
    resource_attributes Map(String, String),
    scope_name String,
    scope_version String
) ENGINE = MergeTree()
PARTITION BY toYYYYMM(timestamp)
ORDER BY (timestamp, metric_name);
```

#### `otel_logs`
Structured log data with trace correlation capabilities.

```sql
CREATE TABLE otel_logs (
    timestamp DateTime64(9),
    trace_id String,
    span_id String,
    severity_text String,
    severity_number Int8,
    body String,
    attributes Map(String, String),
    resource_attributes Map(String, String),
    scope_name String,
    scope_version String
) ENGINE = MergeTree()
PARTITION BY toYYYYMM(timestamp)
ORDER BY (timestamp, trace_id);
```

#### `otel_spans`
ClickHouse internal span data for server-side observability.

```sql
CREATE TABLE otel_spans (
    trace_id String,
    span_id String,
    parent_span_id String,
    operation_name String,
    start_time DateTime64(9),
    finish_time DateTime64(9),
    finish_date Date,
    attribute_names Array(String),
    attribute_values Array(String)
) ENGINE = MergeTree()
PARTITION BY toYYYYMM(finish_date)
ORDER BY (finish_date, finish_time, trace_id);
```

## 🚀 Getting Started

### Connecting to ClickHouse

#### Command Line Client
```bash
clickhouse-client --host=logs.gw.lo --port=9000 --user=default --password=clickhouse --database=logs_db
```

#### HTTP Interface
```bash
curl -X POST 'http://logs.gw.lo:8123' \
  --user 'default:clickhouse' \
  --data-binary 'SELECT version()'
```

#### JDBC URL
```
jdbc:clickhouse://logs.gw.lo:8123/logs_db?user=default&password=clickhouse
```

### Sending Telemetry Data

#### OTLP HTTP (Recommended)
```bash
curl -X POST http://logs.gw.lo:4318/v1/traces \
  -H "Content-Type: application/json" \
  -d @trace-data.json
```

#### Jaeger Thrift HTTP
```bash
curl -X POST http://logs.gw.lo:14268/api/traces \
  -H "Content-Type: application/vnd.jaeger.thrift" \
  --data-binary @jaeger-spans.thrift
```

## 🔧 Configuration Files

### ClickHouse Configuration
- **Main Config**: `/etc/clickhouse-server/config.xml`
- **Users**: `/etc/clickhouse-server/users.d/default-password.xml`
- **Network**: `/etc/clickhouse-server/config.d/listen.xml`
- **OpenTelemetry**: `/etc/clickhouse-server/config.d/opentelemetry.xml`

### OpenTelemetry Collector
- **Configuration**: `/etc/otelcol/config.yaml`
- **Service File**: `/etc/systemd/system/otelcol.service`
- **Logs**: `journalctl -u otelcol -f`

## 🛠️ Management Commands

### Service Management
```bash
# ClickHouse
sudo systemctl start|stop|restart|status clickhouse-server

# OpenTelemetry Collector
sudo systemctl start|stop|restart|status otelcol
```

### Database Operations
```sql
-- View recent traces
SELECT trace_id, operation_name, duration_us, service_name
FROM otel_traces
ORDER BY finish_time DESC
LIMIT 10;

-- Metrics summary
SELECT metric_name, count(), avg(value), max(value)
FROM otel_metrics
WHERE timestamp >= now() - INTERVAL 1 HOUR
GROUP BY metric_name;

-- Log analysis
SELECT severity_text, count()
FROM otel_logs
WHERE timestamp >= now() - INTERVAL 1 DAY
GROUP BY severity_text;

-- ClickHouse internal tracing
SELECT operation_name, count(), avg(finish_time - start_time)
FROM otel_spans
WHERE finish_date >= today() - 1
GROUP BY operation_name;
```

### Health Checks
```bash
# ClickHouse health
curl -f http://logs.gw.lo:8123/ping

# OpenTelemetry Collector metrics
curl http://logs.gw.lo:8888/metrics

# Service status
systemctl is-active clickhouse-server otelcol
```

## 📈 Monitoring and Observability

### Key Metrics to Monitor
- **ClickHouse**:
  - Query execution time
  - Memory usage
  - Disk space utilization
  - Connection count

- **OpenTelemetry Collector**:
  - Data ingestion rate
  - Processing latency
  - Export success rate
  - Memory consumption

### Recommended Queries
```sql
-- Top slowest operations by service
SELECT
    service_name,
    operation_name,
    count() as span_count,
    avg(duration_us) as avg_duration_us,
    max(duration_us) as max_duration_us
FROM otel_traces
WHERE finish_time >= now() - INTERVAL 1 HOUR
GROUP BY service_name, operation_name
ORDER BY avg_duration_us DESC
LIMIT 20;

-- Error rate by service
SELECT
    service_name,
    count() as total_spans,
    countIf(status_code = 2) as error_spans,
    (error_spans / total_spans) * 100 as error_rate_percent
FROM otel_traces
WHERE finish_time >= now() - INTERVAL 1 HOUR
GROUP BY service_name
ORDER BY error_rate_percent DESC;

-- Resource utilization
SELECT
    resource_attributes['service.instance.id'] as instance,
    metric_name,
    avg(value) as avg_value,
    max(value) as max_value
FROM otel_metrics
WHERE metric_name LIKE '%cpu%' OR metric_name LIKE '%memory%'
    AND timestamp >= now() - INTERVAL 1 HOUR
GROUP BY instance, metric_name
ORDER BY instance, metric_name;
```

## 🔐 Security Considerations

- **Authentication**: Default password is set to `clickhouse` - change in production
- **Network**: ClickHouse listens on all interfaces (0.0.0.0)
- **Firewall**: Ensure appropriate firewall rules for your environment
- **SSL/TLS**: Consider enabling encryption for production deployments

## 🐛 Troubleshooting

### Common Issues
1. **Connection Refused**: Check if services are running and ports are open
2. **Authentication Failed**: Verify username/password combination
3. **Data Not Appearing**: Check OpenTelemetry Collector logs for processing errors
4. **High Memory Usage**: Adjust batch processing settings in collector config

### Log Locations
- **ClickHouse Logs**: `/var/log/clickhouse-server/`
- **OpenTelemetry Collector**: `journalctl -u otelcol`
- **System Messages**: `/var/log/syslog`

### Useful Debug Commands
```bash
# Check listening ports
ss -tlnp | grep -E "(8123|9000|4317|4318|14268)"

# Test connectivity
telnet logs.gw.lo 8123
telnet logs.gw.lo 4318

# View recent logs
tail -f /var/log/clickhouse-server/clickhouse-server.log
journalctl -u otelcol -f
```

## 🌐 Web Dashboard

### OpenTelemetry ClickHouse Dashboard
A comprehensive real-time web-based dashboard is available at:
- **URL**: `http://logs.gw.lo/` (accessible on port 80 via nginx proxy)
- **Direct Access**: `http://logs.gw.lo:8080`
- **Service**: `logs-dashboard.service` (systemd managed)
- **Location**: `/opt/logs-dashboard/`

#### Dashboard Features
- **Real-time Statistics**: 24-hour counts for logs, traces, metrics, and spans
- **Interactive Timeline**: Hourly log activity charts with customizable time ranges
- **Recent Activity Tables**: Latest logs, traces, and metrics with filtering
- **System Health**: Live status monitoring of ClickHouse and OpenTelemetry components
- **Auto-refresh**: Automatic data updates every 30 seconds

#### SSD Metrics Dashboard
Advanced SSD monitoring and analytics with smooth temperature visualization:
- **SSD Overview**: `/metrics` → SSD Metrics tab - Multi-device temperature and wear charts
- **Individual SSD Details**: `/ssd/<hostname>/<device>` - Detailed per-drive analytics
- **Features**:
  - **Ultra-smooth temperature charts** with multi-stage smoothing algorithms
  - **Real-time health monitoring** with spare capacity and wear level tracking
  - **Historical analysis** with temperature statistics (daily/weekly/monthly)
  - **SMART data visualization** including power-on hours and media errors
  - **Responsive design** with Bootstrap 5 interface

#### Chart Smoothing Technology
The SSD temperature charts use advanced smoothing algorithms to eliminate visual noise:
- **Multi-stage processing**: Weighted moving average + exponential smoothing
- **Adaptive windows**: 10-30 point smoothing based on data density
- **High tension curves**: 0.8 tension for ultra-smooth line rendering
- **Real-time updates**: Smoothing applied dynamically to live data

#### API Endpoints
```bash
# Health check
curl http://logs.gw.lo/api/health

# Overall statistics
curl http://logs.gw.lo/api/stats

# Recent logs (last 6 hours, limit 100)
curl http://logs.gw.lo/api/logs/recent?hours=6&limit=100

# Log timeline data
curl http://logs.gw.lo/api/logs/timeline?hours=24

# Recent traces
curl http://logs.gw.lo/api/traces/recent?hours=1&limit=50

# Recent metrics summary
curl http://logs.gw.lo/api/metrics/recent?hours=1

# SSD Metrics APIs
curl http://logs.gw.lo/api/metrics/ssd                    # All SSD metrics
curl http://logs.gw.lo/api/metrics/ssd/timeseries?hours=24 # Temperature/wear time series
curl http://logs.gw.lo/api/ssd/pve.gw.lo/nvme0n1          # Individual SSD details
curl http://logs.gw.lo/api/metrics/hosts                   # Host-level metrics
```

#### Dashboard Management
```bash
# Service management
sudo systemctl start|stop|restart|status logs-dashboard

# View logs
journalctl -u logs-dashboard -f

# Configuration
/opt/logs-dashboard/.env.example
```

## 🔬 Technical Implementation Details

### Chart Smoothing Algorithms
The SSD temperature monitoring system implements sophisticated smoothing to handle volatile sensor data:

#### Multi-Stage Processing Pipeline
1. **Data Ingestion**: Raw temperature readings with 1-10°C fluctuations
2. **Weighted Moving Average**: 10-30 point adaptive windowing based on data density
3. **Exponential Smoothing**: Alpha factor 0.1 for trend-following behavior
4. **Curve Rendering**: 0.8 Bézier tension for ultra-smooth visual presentation

#### Implementation Locations
- **Individual SSD Pages**: `/templates/ssd_detail.html` - Multi-stage smoothing with exponential filtering
- **Overview Charts**: `/static/js/metrics.js` - 20-point weighted moving average
- **API Processing**: Proper metric separation in ClickHouse queries

### Database Optimization
- **Partitioning**: Monthly partitions for efficient time-based queries
- **Indexing**: Optimized ORDER BY clauses for timestamp and metric_name access
- **Data Separation**: Temperature and wear metrics stored separately to prevent data mixing

### Performance Features
- **Real-time Updates**: 30-second auto-refresh with WebSocket potential
- **Responsive Design**: Bootstrap 5 grid system for mobile compatibility
- **Lazy Loading**: Charts initialize only when tabs are activated
- **Efficient Queries**: Parameterized time ranges with ClickHouse optimization

### Production Architecture
- **Load Balancing**: Nginx reverse proxy with potential for multiple Flask instances
- **Service Management**: Systemd with automatic restart and logging
- **Data Persistence**: ClickHouse clustering capability for high availability
- **Monitoring**: Self-monitoring through OpenTelemetry metrics

## 🏆 Recent Improvements

### SSD Temperature Chart Smoothing (September 2025)
**Problem**: Temperature charts displayed jagged "up and down" patterns due to volatile SSD sensor data (48°C → 55°C → 53°C fluctuations)

**Solution Implemented**:
- **Multi-stage smoothing algorithm** combining weighted moving average and exponential smoothing
- **Adaptive window sizing** (10-30 points based on data density)
- **Ultra-high chart tension** (0.8) for Bézier curve smoothing
- **Real-time processing** applied to both overview and individual device pages

**Technical Details**:
- Modified `updateCharts()` function in `/templates/ssd_detail.html`
- Enhanced `updateSSDCharts()` in `/static/js/metrics.js`
- Improved ClickHouse query structure to prevent data mixing
- Added exponential smoothing with α=0.1 for trend following

**Result**: Temperature history charts now display smooth, professional trend lines that eliminate visual noise while preserving temperature pattern accuracy.

### Web Dashboard Infrastructure
**Implemented**:
- **Nginx reverse proxy** setup for production deployment (port 80)
- **Direct Flask access** maintained for development (port 8080)
- **Automatic service management** with systemd integration
- **Health monitoring** endpoints for system status verification

## 🎯 Next Steps

### Immediate Enhancements
1. **Authentication**: Add user authentication to the dashboard
2. **HTTPS**: Enable SSL/TLS for secure access
3. **Alerting**: Configure monitoring alerts based on SLOs/SLIs
4. **Mobile Optimization**: Enhanced responsive design for mobile devices

### Long-term Architecture
1. **Retention Policies**: Implement data retention policies for long-term storage
2. **Clustering**: Consider ClickHouse clustering for high-availability deployments
3. **WebSocket Integration**: Real-time updates without polling
4. **Advanced Analytics**: Predictive SSD failure analysis using temperature trends

### Security & Compliance
1. **Access Controls**: Role-based access to sensitive metrics
2. **Audit Logging**: Track dashboard access and administrative actions
3. **Data Encryption**: Encrypt sensitive metrics data at rest
4. **Compliance**: GDPR/SOX compliance for log data handling

---

**Deployment**: Production-ready on Debian 13 (trixie)
**Last Updated**: September 2025
**Maintained By**: logs.gw.lo infrastructure team
**Chart Smoothing**: Multi-stage algorithm with exponential filtering
**Performance**: Optimized for real-time SSD monitoring and analytics