# logs.gw.lo - OpenTelemetry ClickHouse Integration

A comprehensive observability platform built on ClickHouse with full OpenTelemetry integration for collecting, storing, and analyzing traces, metrics, and logs.

## 🏗️ Architecture Overview

This project provides a complete observability stack running on `logs.gw.lo`:

- **ClickHouse Server** - High-performance columnar database optimized for analytics
- **OpenTelemetry Collector** - Vendor-neutral telemetry data collection and processing
- **Database Schema** - Structured tables for traces, metrics, and logs
- **External Access** - Configured for remote connections and data ingestion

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
A real-time web-based dashboard is available at:
- **URL**: `http://logs.gw.lo:8080`
- **Service**: `logs-dashboard.service` (systemd managed)
- **Location**: `/opt/logs-dashboard/`

#### Dashboard Features
- **Real-time Statistics**: 24-hour counts for logs, traces, metrics, and spans
- **Interactive Timeline**: Hourly log activity charts with customizable time ranges
- **Recent Activity Tables**: Latest logs, traces, and metrics with filtering
- **System Health**: Live status monitoring of ClickHouse and OpenTelemetry components
- **Auto-refresh**: Automatic data updates every 30 seconds

#### API Endpoints
```bash
# Health check
curl http://logs.gw.lo:8080/api/health

# Overall statistics
curl http://logs.gw.lo:8080/api/stats

# Recent logs (last 6 hours, limit 100)
curl http://logs.gw.lo:8080/api/logs/recent?hours=6&limit=100

# Log timeline data
curl http://logs.gw.lo:8080/api/logs/timeline?hours=24

# Recent traces
curl http://logs.gw.lo:8080/api/traces/recent?hours=1&limit=50

# Recent metrics summary
curl http://logs.gw.lo:8080/api/metrics/recent?hours=1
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

## 🎯 Next Steps

1. **Authentication**: Add user authentication to the dashboard
2. **Alerting**: Configure monitoring alerts based on SLOs/SLIs
3. **Retention**: Implement data retention policies for long-term storage
4. **Scaling**: Consider clustering for high-availability deployments
5. **Security**: Enable HTTPS and additional access controls

---

**Deployment**: Production-ready on Debian 13 (trixie)
**Last Updated**: September 2025
**Maintained By**: logs.gw.lo infrastructure team