#!/usr/bin/env python3
"""
OpenTelemetry ClickHouse Dashboard
A real-time web dashboard for monitoring logs, traces, and metrics
"""

from flask import Flask, render_template, jsonify, request
import clickhouse_connect
import json
from datetime import datetime, timedelta
import logging
import os
import glob
from pathlib import Path

# Configure logging - reduce verbosity
logging.basicConfig(level=logging.WARNING)
logger = logging.getLogger(__name__)

# Suppress werkzeug HTTP request logs
logging.getLogger('werkzeug').setLevel(logging.WARNING)

# Load version from VERSION file
def get_version():
    try:
        version_file = Path(__file__).parent.parent / 'VERSION'
        if version_file.exists():
            return version_file.read_text().strip()
        return "1.0.0-dev"
    except Exception:
        return "1.0.0-dev"

app = Flask(__name__)
APP_VERSION = get_version()

# ClickHouse configuration
CLICKHOUSE_HOST = os.environ.get('CLICKHOUSE_HOST', 'localhost')
CLICKHOUSE_PORT = int(os.environ.get('CLICKHOUSE_PORT', 8123))
CLICKHOUSE_USER = os.environ.get('CLICKHOUSE_USER', 'default')
CLICKHOUSE_PASSWORD = os.environ.get('CLICKHOUSE_PASSWORD', 'clickhouse')
CLICKHOUSE_DATABASE = os.environ.get('CLICKHOUSE_DATABASE', 'logs_db')

def get_clickhouse_client():
    """Create ClickHouse client connection"""
    try:
        client = clickhouse_connect.get_client(
            host=CLICKHOUSE_HOST,
            port=CLICKHOUSE_PORT,
            username=CLICKHOUSE_USER,
            password=CLICKHOUSE_PASSWORD,
            database=CLICKHOUSE_DATABASE
        )
        return client
    except Exception as e:
        logger.error(f"Failed to connect to ClickHouse: {e}")
        return None

@app.route('/')
def dashboard():
    """Main dashboard page"""
    return render_template('dashboard.html')

@app.route('/test.html')
def test_page():
    """Test page for debugging API issues"""
    with open('/opt/logs-dashboard/test.html', 'r') as f:
        return f.read()

@app.route('/api/stats')
def get_stats():
    """Get overall statistics"""
    client = get_clickhouse_client()
    if not client:
        return jsonify({'error': 'Database connection failed'}), 500

    try:
        # Get total log counts by table
        stats = {}

        # OpenTelemetry logs
        result = client.query("SELECT count() FROM otel_logs WHERE timestamp >= now() - INTERVAL 24 HOUR")
        stats['otel_logs_24h'] = result.result_rows[0][0] if result.result_rows else 0

        # OpenTelemetry traces
        result = client.query("SELECT count() FROM otel_traces WHERE finish_time >= now() - INTERVAL 24 HOUR")
        stats['otel_traces_24h'] = result.result_rows[0][0] if result.result_rows else 0

        # OpenTelemetry metrics
        result = client.query("SELECT count() FROM otel_metrics WHERE timestamp >= now() - INTERVAL 24 HOUR")
        stats['otel_metrics_24h'] = result.result_rows[0][0] if result.result_rows else 0

        # ClickHouse internal spans
        result = client.query("SELECT count() FROM otel_spans WHERE finish_time >= now() - INTERVAL 24 HOUR")
        stats['internal_spans_24h'] = result.result_rows[0][0] if result.result_rows else 0

        # Host logs (if exists)
        try:
            result = client.query("SELECT count() FROM host_logs WHERE timestamp >= now() - INTERVAL 24 HOUR")
            stats['host_logs_24h'] = result.result_rows[0][0] if result.result_rows else 0
        except:
            stats['host_logs_24h'] = 0

        return jsonify(stats)

    except Exception as e:
        logger.error(f"Failed to get stats: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/logs/recent')
def get_recent_logs():
    """Get recent log entries"""
    client = get_clickhouse_client()
    if not client:
        return jsonify({'error': 'Database connection failed'}), 500

    hours = request.args.get('hours', 1, type=int)
    limit = request.args.get('limit', 100, type=int)

    try:
        # Try to get from OpenTelemetry logs first
        query = f"""
        SELECT
            timestamp,
            body as message,
            severity_text as level,
            resource_attributes['service.name'] as service,
            resource_attributes['hostname'] as hostname,
            attributes
        FROM otel_logs
        WHERE timestamp >= now() - INTERVAL {hours} HOUR
        ORDER BY timestamp DESC
        LIMIT {limit}
        """

        result = client.query(query)

        logs = []
        for row in result.result_rows:
            logs.append({
                'timestamp': row[0].isoformat() if row[0] else '',
                'message': str(row[1]) if row[1] else '',
                'level': str(row[2]) if row[2] else 'INFO',
                'service': str(row[3]) if row[3] else 'unknown',
                'hostname': str(row[4]) if row[4] else 'unknown',
                'attributes': dict(row[5]) if row[5] else {}
            })

        # If no OpenTelemetry logs, try host_logs
        if not logs:
            try:
                query = f"""
                SELECT
                    timestamp,
                    message,
                    level,
                    service_name as service,
                    source_host as hostname,
                    tag
                FROM host_logs
                WHERE timestamp >= now() - INTERVAL {hours} HOUR
                ORDER BY timestamp DESC
                LIMIT {limit}
                """

                result = client.query(query)

                for row in result.result_rows:
                    logs.append({
                        'timestamp': row[0].isoformat() if row[0] else '',
                        'message': str(row[1]) if row[1] else '',
                        'level': str(row[2]) if row[2] else 'INFO',
                        'service': str(row[3]) if row[3] else 'unknown',
                        'hostname': str(row[4]) if row[4] else 'unknown',
                        'tag': str(row[5]) if row[5] else ''
                    })
            except:
                pass  # host_logs table might not exist

        return jsonify(logs)

    except Exception as e:
        logger.error(f"Failed to get recent logs: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/logs/timeline')
def get_logs_timeline():
    """Get log counts over time for timeline chart"""
    client = get_clickhouse_client()
    if not client:
        return jsonify({'error': 'Database connection failed'}), 500

    hours = request.args.get('hours', 24, type=int)

    try:
        # Get hourly log counts
        query = f"""
        SELECT
            toStartOfHour(timestamp) as hour,
            count() as count
        FROM otel_logs
        WHERE timestamp >= now() - INTERVAL {hours} HOUR
        GROUP BY hour
        ORDER BY hour
        """

        result = client.query(query)

        timeline = []
        for row in result.result_rows:
            timeline.append({
                'timestamp': row[0].strftime('%Y-%m-%d %H:00:00') if row[0] else '',
                'count': int(row[1])
            })

        # Fill in missing hours with 0 counts
        if timeline:
            start_time = datetime.now() - timedelta(hours=hours)
            current_time = start_time
            timeline_dict = {item['timestamp']: item['count'] for item in timeline}

            filled_timeline = []
            while current_time <= datetime.now():
                hour_str = current_time.strftime('%Y-%m-%d %H:00:00')
                filled_timeline.append({
                    'timestamp': hour_str,
                    'count': timeline_dict.get(hour_str, 0)
                })
                current_time += timedelta(hours=1)

            return jsonify(filled_timeline)

        return jsonify(timeline)

    except Exception as e:
        logger.error(f"Failed to get logs timeline: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/traces/recent')
def get_recent_traces():
    """Get recent trace data"""
    client = get_clickhouse_client()
    if not client:
        return jsonify({'error': 'Database connection failed'}), 500

    hours = request.args.get('hours', 1, type=int)
    limit = request.args.get('limit', 50, type=int)

    try:
        query = f"""
        SELECT
            trace_id,
            span_id,
            operation_name,
            start_time,
            finish_time,
            duration_us,
            service_name,
            status_code,
            status_message
        FROM otel_traces
        WHERE finish_time >= now() - INTERVAL {hours} HOUR
        ORDER BY finish_time DESC
        LIMIT {limit}
        """

        result = client.query(query)

        traces = []
        for row in result.result_rows:
            traces.append({
                'trace_id': str(row[0]),
                'span_id': str(row[1]),
                'operation': str(row[2]) if row[2] else '',
                'start_time': row[3].isoformat() if row[3] else '',
                'finish_time': row[4].isoformat() if row[4] else '',
                'duration_ms': round(int(row[5]) / 1000, 2) if row[5] else 0,
                'service': str(row[6]) if row[6] else 'unknown',
                'status': int(row[7]) if row[7] else 0,
                'status_message': str(row[8]) if row[8] else ''
            })

        return jsonify(traces)

    except Exception as e:
        logger.error(f"Failed to get recent traces: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/metrics/recent')
def get_recent_metrics():
    """Get recent metrics data"""
    client = get_clickhouse_client()
    if not client:
        return jsonify({'error': 'Database connection failed'}), 500

    hours = request.args.get('hours', 1, type=int)

    try:
        query = f"""
        SELECT
            metric_name,
            count() as count,
            avg(value) as avg_value,
            max(value) as max_value,
            min(value) as min_value
        FROM otel_metrics
        WHERE timestamp >= now() - INTERVAL {hours} HOUR
        GROUP BY metric_name
        ORDER BY count DESC
        LIMIT 20
        """

        result = client.query(query)

        metrics = []
        for row in result.result_rows:
            metrics.append({
                'name': str(row[0]),
                'count': int(row[1]),
                'avg_value': round(float(row[2]), 4) if row[2] else 0,
                'max_value': round(float(row[3]), 4) if row[3] else 0,
                'min_value': round(float(row[4]), 4) if row[4] else 0
            })

        return jsonify(metrics)

    except Exception as e:
        logger.error(f"Failed to get recent metrics: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/host_logs/recent')
def get_recent_host_logs():
    """Get recent host log entries"""
    client = get_clickhouse_client()
    if not client:
        return jsonify({'error': 'Database connection failed'}), 500

    hours = request.args.get('hours', 6, type=int)
    limit = request.args.get('limit', 100, type=int)
    hostname_filter = request.args.get('hostname', '')

    try:
        where_conditions = [f"timestamp >= now() - INTERVAL {hours} HOUR"]

        if hostname_filter:
            where_conditions.append(f"hostname = '{hostname_filter}'")

        query = f"""
        SELECT
            timestamp,
            message,
            level,
            service_name as service,
            hostname,
            tag,
            environment
        FROM host_logs
        WHERE {' AND '.join(where_conditions)}
        ORDER BY timestamp DESC
        LIMIT {limit}
        """

        result = client.query(query)

        logs = []
        for row in result.result_rows:
            logs.append({
                'timestamp': row[0].isoformat() if row[0] else '',
                'message': str(row[1]) if row[1] else '',
                'level': str(row[2]) if row[2] else 'INFO',
                'service': str(row[3]) if row[3] else 'unknown',
                'hostname': str(row[4]) if row[4] else 'unknown',
                'tag': str(row[5]) if row[5] else '',
                'environment': str(row[6]) if row[6] else 'unknown'
            })

        return jsonify(logs)

    except Exception as e:
        logger.error(f"Failed to get recent host logs: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/host/<hostname>/logs')
def get_host_logs(hostname):
    """Get logs for a specific hostname"""
    client = get_clickhouse_client()
    if not client:
        return jsonify({'error': 'Database connection failed'}), 500

    hours = request.args.get('hours', 24, type=int)
    limit = request.args.get('limit', 500, type=int)

    try:
        # Get both host_logs and otel_logs for the hostname
        host_logs_query = f"""
        SELECT
            timestamp,
            'host' as log_type,
            message,
            level,
            service_name as service,
            hostname,
            tag,
            environment
        FROM host_logs
        WHERE hostname = '{hostname}' AND timestamp >= now() - INTERVAL {hours} HOUR
        """

        otel_logs_query = f"""
        SELECT
            timestamp,
            'otel' as log_type,
            body as message,
            severity_text as level,
            resource_attributes['service.name'] as service,
            resource_attributes['hostname'] as hostname,
            attributes['tag'] as tag,
            'production' as environment
        FROM otel_logs
        WHERE resource_attributes['hostname'] = '{hostname}' AND timestamp >= now() - INTERVAL {hours} HOUR
        """

        # Combine both queries with UNION
        combined_query = f"""
        SELECT * FROM (
            {host_logs_query}
            UNION ALL
            {otel_logs_query}
        ) ORDER BY timestamp DESC LIMIT {limit}
        """

        result = client.query(combined_query)

        logs = []
        for row in result.result_rows:
            logs.append({
                'timestamp': row[0].isoformat() if row[0] else '',
                'log_type': str(row[1]),
                'message': str(row[2]) if row[2] else '',
                'level': str(row[3]) if row[3] else 'INFO',
                'service': str(row[4]) if row[4] else 'unknown',
                'hostname': str(row[5]) if row[5] else hostname,
                'tag': str(row[6]) if row[6] else '',
                'environment': str(row[7]) if row[7] else 'unknown'
            })

        return jsonify({
            'hostname': hostname,
            'total_logs': len(logs),
            'hours': hours,
            'logs': logs
        })

    except Exception as e:
        logger.error(f"Failed to get logs for host {hostname}: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/host/<hostname>')
def host_logs_page(hostname):
    """Dedicated page for viewing logs from a specific host"""
    return render_template('host_logs.html', hostname=hostname)

@app.route('/metrics')
def metrics_page():
    """Metrics dashboard page"""
    return render_template('metrics.html')

@app.route('/api/metrics/hosts')
def get_host_metrics():
    """Get recent host system metrics formatted for the frontend"""
    client = get_clickhouse_client()
    if not client:
        return jsonify({'error': 'Database connection failed'}), 500

    hours = request.args.get('hours', 24, type=int)
    hostname_filter = request.args.get('hostname', '')

    try:
        # Build hostname filter condition
        hostname_condition = ""
        if hostname_filter:
            hostname_condition = f"AND resource_attributes['hostname'] = '{hostname_filter}'"

        # Get aggregated metrics per host with latest values
        query = f"""
        WITH latest_metrics AS (
            SELECT
                resource_attributes['hostname'] as hostname,
                metric_name,
                attributes,
                value,
                timestamp,
                ROW_NUMBER() OVER (PARTITION BY resource_attributes['hostname'], metric_name ORDER BY timestamp DESC) as rn
            FROM otel_metrics
            WHERE timestamp >= now() - INTERVAL {hours} HOUR
            {hostname_condition}
        )
        SELECT
            hostname,
            any(CASE WHEN metric_name = 'system.cpu.utilization' THEN value END) as cpu_percent,
            any(CASE WHEN metric_name = 'system.memory.utilization' THEN value END) as memory_percent,
            any(CASE WHEN metric_name = 'system.filesystem.utilization' THEN value END) as disk_percent,
            any(CASE WHEN metric_name = 'system.network.io' AND attributes['direction'] = 'transmit' THEN value END) as network_bytes_sent,
            any(CASE WHEN metric_name = 'system.network.io' AND attributes['direction'] = 'receive' THEN value END) as network_bytes_recv,
            max(timestamp) as last_updated
        FROM latest_metrics
        WHERE rn = 1
        GROUP BY hostname
        HAVING hostname IS NOT NULL AND hostname != ''
        ORDER BY hostname
        """

        result = client.query(query)

        host_metrics = []
        for row in result.result_rows:
            host_metrics.append({
                'hostname': str(row[0]) if row[0] else 'unknown',
                'cpu_percent': round(float(row[1]), 2) if row[1] else 0,
                'memory_percent': round(float(row[2]), 2) if row[2] else 0,
                'disk_percent': round(float(row[3]), 2) if row[3] else 0,
                'network_bytes_sent': int(row[4]) if row[4] else 0,
                'network_bytes_recv': int(row[5]) if row[5] else 0,
                'timestamp': row[6].isoformat() if row[6] else datetime.now().isoformat()
            })

        return jsonify(host_metrics)

    except Exception as e:
        logger.error(f"Failed to get host metrics: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/metrics/ssd')
def get_ssd_metrics():
    """Get SSD metrics formatted for the table display"""
    client = get_clickhouse_client()
    if not client:
        return jsonify({'error': 'Database connection failed'}), 500

    hostname_filter = request.args.get('hostname', '')

    try:
        # Build hostname filter condition
        hostname_condition = ""
        if hostname_filter:
            hostname_condition = f"AND resource_attributes['hostname'] = '{hostname_filter}'"

        # Get latest SSD metrics per device
        query = f"""
        WITH latest_ssd_metrics AS (
            SELECT
                resource_attributes['hostname'] as hostname,
                attributes['device'] as device,
                attributes['model'] as model,
                attributes['serial_number'] as serial_number,
                attributes['firmware_version'] as firmware_version,
                metric_name,
                value,
                timestamp,
                ROW_NUMBER() OVER (PARTITION BY resource_attributes['hostname'], attributes['device'], metric_name ORDER BY timestamp DESC) as rn
            FROM otel_metrics
            WHERE metric_name LIKE 'ssd.%'
            AND timestamp >= now() - INTERVAL 24 HOUR
            {hostname_condition}
        )
        SELECT
            hostname,
            device,
            any(model) as model,
            any(CASE WHEN metric_name = 'ssd.temperature' THEN value END) as temperature,
            any(CASE WHEN metric_name = 'ssd.power_on_hours' THEN value END) as power_on_hours,
            any(CASE WHEN metric_name = 'ssd.wear_leveling' THEN value END) as wear_leveling_count,
            any(CASE WHEN metric_name = 'ssd.health_status' THEN CASE WHEN value = 1 THEN 'PASSED' ELSE 'FAILED' END END) as health_status,
            any(CASE WHEN metric_name = 'ssd.info' THEN serial_number END) as serial_number,
            any(CASE WHEN metric_name = 'ssd.info' THEN firmware_version END) as firmware_version,
            max(timestamp) as timestamp
        FROM latest_ssd_metrics
        WHERE rn = 1
        GROUP BY hostname, device
        HAVING hostname IS NOT NULL AND device IS NOT NULL
        ORDER BY hostname, device
        """

        result = client.query(query)

        ssd_metrics = []
        for row in result.result_rows:
            ssd_metrics.append({
                'hostname': str(row[0]) if row[0] else 'unknown',
                'device': str(row[1]) if row[1] else 'unknown',
                'model': str(row[2]) if row[2] else 'Unknown',
                'temperature': int(row[3]) if row[3] else None,
                'power_on_hours': int(row[4]) if row[4] else None,
                'wear_leveling_count': round(float(row[5]), 1) if row[5] else None,
                'health_status': str(row[6]) if row[6] else 'Unknown',
                'serial_number': str(row[7]) if row[7] else 'N/A',
                'firmware_version': str(row[8]) if row[8] else 'N/A',
                'timestamp': row[9].isoformat() if row[9] else datetime.now().isoformat()
            })

        return jsonify(ssd_metrics)

    except Exception as e:
        logger.error(f"Failed to get SSD metrics: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/metrics/ssd/timeseries')
def get_ssd_timeseries():
    """Get SSD metrics over time for charting"""
    client = get_clickhouse_client()
    if not client:
        return jsonify({'error': 'Database connection failed'}), 500

    hours = request.args.get('hours', 24, type=int)
    hostname_filter = request.args.get('hostname', '')

    try:
        # Build hostname filter condition
        hostname_condition = ""
        if hostname_filter:
            hostname_condition = f"AND resource_attributes['hostname'] = '{hostname_filter}'"

        # Use a single query with conditional aggregation to properly handle mixed data
        query = f"""
        SELECT
            timestamp,
            resource_attributes['hostname'] as hostname,
            attributes['device'] as device,
            metric_name,
            any(CASE WHEN metric_name = 'ssd.temperature' THEN value END) as temperature,
            any(CASE WHEN metric_name = 'ssd.wear_leveling' THEN value END) as wear_leveling_count
        FROM otel_metrics
        WHERE metric_name IN ('ssd.temperature', 'ssd.wear_leveling')
        AND timestamp >= now() - INTERVAL {hours} HOUR
        {hostname_condition}
        GROUP BY timestamp, hostname, device, metric_name
        ORDER BY timestamp, hostname, device, metric_name
        """

        result = client.query(query)

        # Process the results to create separate records for each metric type
        timeseries = []
        for row in result.result_rows:
            timestamp_iso = row[0].isoformat() if row[0] else datetime.now().isoformat()
            hostname = str(row[1]) if row[1] else 'unknown'
            device = str(row[2]) if row[2] else 'unknown'
            metric_name = str(row[3]) if row[3] else ''
            temperature = float(row[4]) if row[4] is not None else None
            wear_count = float(row[5]) if row[5] is not None else None

            if metric_name == 'ssd.temperature' and temperature is not None:
                timeseries.append({
                    'timestamp': timestamp_iso,
                    'hostname': hostname,
                    'device': device,
                    'metric_name': 'ssd.temperature',
                    'temperature': temperature,
                    'wear_leveling_count': None
                })
            elif metric_name == 'ssd.wear_leveling' and wear_count is not None:
                timeseries.append({
                    'timestamp': timestamp_iso,
                    'hostname': hostname,
                    'device': device,
                    'metric_name': 'ssd.wear_leveling',
                    'temperature': None,
                    'wear_leveling_count': wear_count
                })

        return jsonify(timeseries)

    except Exception as e:
        logger.error(f"Failed to get SSD timeseries: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/metrics/system/timeseries')
def get_system_timeseries():
    """Get system metrics over time for charting"""
    client = get_clickhouse_client()
    if not client:
        return jsonify({'error': 'Database connection failed'}), 500

    hours = request.args.get('hours', 24, type=int)
    hostname_filter = request.args.get('hostname', '')
    metric_filter = request.args.get('metric', '')

    try:
        # Build hostname filter condition
        hostname_condition = ""
        if hostname_filter:
            hostname_condition = f"AND resource_attributes['hostname'] = '{hostname_filter}'"

        # Build metric filter condition
        metric_condition = ""
        if metric_filter:
            metric_condition = f"AND metric_name = '{metric_filter}'"

        # Get system metrics over time
        query = f"""
        SELECT
            toUnixTimestamp(timestamp) * 1000 as timestamp_ms,
            resource_attributes['hostname'] as hostname,
            metric_name,
            value,
            unit
        FROM otel_metrics
        WHERE timestamp >= now() - INTERVAL {hours} HOUR
        AND metric_name IN ('system.cpu.utilization', 'system.memory.utilization',
                           'system.filesystem.utilization', 'system.network.io')
        {hostname_condition}
        {metric_condition}
        ORDER BY timestamp ASC, hostname ASC, metric_name ASC
        """

        result = client.query(query)

        # Group data by metric and hostname
        timeseries_data = {}
        for row in result.result_rows:
            timestamp_ms, hostname, metric_name, value, unit = row

            if metric_name not in timeseries_data:
                timeseries_data[metric_name] = {}

            if hostname not in timeseries_data[metric_name]:
                timeseries_data[metric_name][hostname] = {
                    'label': f"{hostname} - {metric_name}",
                    'data': [],
                    'unit': unit
                }

            timeseries_data[metric_name][hostname]['data'].append({
                'x': timestamp_ms,
                'y': value
            })

        return jsonify(timeseries_data)

    except Exception as e:
        logger.error(f"Failed to get system timeseries: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/metrics/summary')
def get_metrics_summary():
    """Get metrics summary for dashboard"""
    client = get_clickhouse_client()
    if not client:
        return jsonify({'error': 'Database connection failed'}), 500

    try:
        # Get counts by metric type
        query = """
        SELECT
            CASE
                WHEN metric_name LIKE 'system.%' THEN 'system'
                WHEN metric_name LIKE 'ssd.%' THEN 'ssd'
                ELSE 'other'
            END as metric_type,
            count(DISTINCT resource_attributes['hostname']) as host_count,
            count() as total_metrics,
            max(timestamp) as last_updated
        FROM otel_metrics
        WHERE timestamp >= now() - INTERVAL 1 HOUR
        GROUP BY metric_type
        """

        result = client.query(query)

        summary = {}
        for row in result.result_rows:
            metric_type = str(row[0])
            summary[metric_type] = {
                'host_count': int(row[1]),
                'total_metrics': int(row[2]),
                'last_updated': row[3].isoformat() if row[3] else ''
            }

        # Get unique hosts with SSD devices
        ssd_query = """
        SELECT
            resource_attributes['hostname'] as hostname,
            count(DISTINCT attributes['device_name']) as ssd_count
        FROM otel_metrics
        WHERE metric_name LIKE 'ssd.%'
        AND timestamp >= now() - INTERVAL 1 HOUR
        GROUP BY hostname
        ORDER BY hostname
        """

        ssd_result = client.query(ssd_query)

        hosts_with_ssds = []
        for row in ssd_result.result_rows:
            hosts_with_ssds.append({
                'hostname': str(row[0]) if row[0] else 'unknown',
                'ssd_count': int(row[1])
            })

        return jsonify({
            'summary': summary,
            'hosts_with_ssds': hosts_with_ssds
        })

    except Exception as e:
        logger.error(f"Failed to get metrics summary: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/health')
def health_check():
    """Health check endpoint"""
    client = get_clickhouse_client()
    if not client:
        return jsonify({'status': 'unhealthy', 'message': 'Database connection failed', 'version': APP_VERSION}), 500

    try:
        result = client.query("SELECT 1")
        return jsonify({'status': 'healthy', 'version': APP_VERSION, 'timestamp': datetime.now().isoformat()})
    except Exception as e:
        return jsonify({'status': 'unhealthy', 'message': str(e), 'version': APP_VERSION}), 500

@app.route('/api/version')
def version():
    """Get application version information"""
    try:
        # Get git commit info if available
        git_info = {}
        try:
            git_hash = os.popen('git rev-parse --short HEAD 2>/dev/null').read().strip()
            git_branch = os.popen('git branch --show-current 2>/dev/null').read().strip()
            git_date = os.popen('git log -1 --format=%cd --date=iso 2>/dev/null').read().strip()

            if git_hash:
                git_info = {
                    'commit': git_hash,
                    'branch': git_branch or 'unknown',
                    'date': git_date or 'unknown'
                }
        except Exception:
            pass

        return jsonify({
            'version': APP_VERSION,
            'git': git_info,
            'timestamp': datetime.now().isoformat()
        })

    except Exception as e:
        return jsonify({
            'error': str(e),
            'version': APP_VERSION,
            'timestamp': datetime.now().isoformat()
        }), 500

@app.route('/api/metrics/ingest', methods=['POST'])
def ingest_metrics():
    """Ingest metrics from remote collectors"""
    logger.info("Starting metrics ingest API call")
    client = get_clickhouse_client()
    if not client:
        logger.error("ClickHouse client creation failed")
        return jsonify({'error': 'Database connection failed'}), 500

    try:
        logger.info("Parsing JSON data")
        data = request.get_json()
        logger.info(f"Received data: {type(data)}, keys: {list(data.keys()) if data else 'None'}")
        if not data or 'metrics' not in data:
            logger.error(f"Invalid payload: data={data}")
            return jsonify({'error': 'Invalid payload'}), 400

        metrics = data['metrics']
        if not metrics:
            return jsonify({'message': 'No metrics to insert'}), 200

        # Convert metrics to column format for ClickHouse insertion
        metrics_data = []
        for metric in metrics:
            try:
                # Parse timestamp
                timestamp_str = metric['timestamp']
                # Handle various timestamp formats
                if timestamp_str.endswith('Z'):
                    timestamp_str = timestamp_str.replace('Z', '+00:00')
                elif '+' not in timestamp_str and 'T' in timestamp_str:
                    # Add UTC timezone if missing
                    timestamp_str = timestamp_str + '+00:00'

                timestamp = datetime.fromisoformat(timestamp_str)

                metrics_data.append([
                    metric['metric_name'],
                    timestamp,
                    float(metric['value']),
                    metric.get('unit', ''),
                    metric.get('attributes', {}),
                    metric.get('resource_attributes', {}),
                    metric.get('scope_name', ''),
                    metric.get('scope_version', '')
                ])
            except Exception as e:
                logger.warning(f"Skipping invalid metric: {e}, metric: {metric}")
                continue

        if metrics_data:
            logger.info(f"About to insert {len(metrics_data)} metrics. Sample: {metrics_data[0]}")
            # Insert metrics into ClickHouse
            try:
                client.insert('otel_metrics', metrics_data,
                             column_names=['metric_name', 'timestamp', 'value', 'unit',
                                         'attributes', 'resource_attributes', 'scope_name', 'scope_version'])
                logger.info(f"Successfully inserted {len(metrics_data)} metrics via HTTP API")
                return jsonify({'message': f'Successfully inserted {len(metrics_data)} metrics'})
            except Exception as insert_error:
                logger.error(f"ClickHouse insert failed: {insert_error}")
                raise insert_error
        else:
            return jsonify({'message': 'No valid metrics to insert'}), 400

    except Exception as e:
        import traceback
        logger.error(f"Failed to ingest metrics via HTTP: {e}")
        logger.error(f"Full traceback: {traceback.format_exc()}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/hosts')
def get_hosts():
    """Get list of available hosts for monitoring"""
    try:
        # Get hosts from remote log directories
        remote_log_path = '/var/log/remote'
        hosts = []

        if os.path.exists(remote_log_path):
            # Get all directories in /var/log/remote that contain syslog files
            for host_dir in os.listdir(remote_log_path):
                host_path = os.path.join(remote_log_path, host_dir)
                if os.path.isdir(host_path):
                    # Skip IP addresses and unwanted hostnames
                    import re
                    if re.match(r'^\d+\.\d+\.\d+\.\d+$', host_dir):  # Skip IP addresses
                        continue
                    if host_dir in ['upperdecks']:  # Skip specific unwanted hosts
                        continue

                    # Check if directory contains syslog files
                    syslog_files = glob.glob(os.path.join(host_path, 'syslog*.log'))

                    # Include certain hosts even if they don't have logs yet
                    should_include = bool(syslog_files) or host_dir in ['pvex.gw.lo']

                    if should_include:
                        if syslog_files:
                            # Get latest file modification time for activity status
                            latest_mod = max(os.path.getmtime(f) for f in syslog_files)
                            file_count = len(syslog_files)
                        else:
                            # No logs yet, use directory modification time
                            latest_mod = os.path.getmtime(host_path)
                            file_count = 0

                        # Determine display name (prefer FQDN if available)
                        display_name = host_dir
                        if host_dir == 'logs':
                            display_name = 'logs.gw.lo'
                        elif host_dir == 'pve':
                            display_name = 'pve.gw.lo'
                        elif host_dir == 'pvex.gw.lo':
                            display_name = 'pvex.gw.lo'
                        elif not '.' in host_dir:
                            # Try to add .gw.lo for short hostnames
                            display_name = f"{host_dir}.gw.lo"

                        hosts.append({
                            'hostname': host_dir,           # Internal hostname for filtering
                            'display_name': display_name,   # Display name for UI
                            'last_activity': latest_mod,
                            'file_count': file_count,
                            'active': (datetime.now().timestamp() - latest_mod) < 300  # Active if logs within 5 minutes
                        })

        # Sort by display name
        hosts.sort(key=lambda x: x['display_name'])

        return jsonify(hosts)

    except Exception as e:
        logger.error(f"Failed to get hosts: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/hosts/<hostname>/status')
def get_host_status(hostname):
    """Get detailed status for a specific host"""
    try:
        remote_log_path = f'/var/log/remote/{hostname}'

        if not os.path.exists(remote_log_path):
            return jsonify({'error': 'Host not found'}), 404

        # Get syslog files for this host
        syslog_files = glob.glob(os.path.join(remote_log_path, 'syslog*.log'))

        if not syslog_files:
            return jsonify({'error': 'No syslog files found'}), 404

        status = {
            'hostname': hostname,
            'log_files': [],
            'total_size': 0,
            'latest_activity': 0
        }

        for file_path in syslog_files:
            file_stat = os.stat(file_path)
            file_info = {
                'filename': os.path.basename(file_path),
                'size': file_stat.st_size,
                'modified': file_stat.st_mtime
            }
            status['log_files'].append(file_info)
            status['total_size'] += file_stat.st_size
            status['latest_activity'] = max(status['latest_activity'], file_stat.st_mtime)

        return jsonify(status)

    except Exception as e:
        logger.error(f"Failed to get host status: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/ssd/<hostname>/<device>')
def get_ssd_details(hostname, device):
    """Get detailed stats for a specific SSD drive"""
    client = get_clickhouse_client()
    if not client:
        return jsonify({'error': 'Database connection failed'}), 500

    try:
        # Get current SSD stats
        current_query = """
        SELECT
            resource_attributes['hostname'] as hostname,
            attributes['device'] as device,
            attributes['model'] as model,
            MAX(timestamp) as last_update,
            argMax(CASE WHEN metric_name = 'ssd.temperature' THEN value END,
                   CASE WHEN metric_name = 'ssd.temperature' THEN timestamp END) as current_temp,
            argMax(CASE WHEN metric_name = 'ssd.power_on_hours' THEN value END,
                   CASE WHEN metric_name = 'ssd.power_on_hours' THEN timestamp END) as power_hours,
            argMax(CASE WHEN metric_name = 'ssd.wear_leveling' THEN value END,
                   CASE WHEN metric_name = 'ssd.wear_leveling' THEN timestamp END) as wear_level,
            argMax(CASE WHEN metric_name = 'ssd.health_status' THEN
                CASE WHEN value = 1 THEN 'PASSED' ELSE 'FAILED' END
            END, CASE WHEN metric_name = 'ssd.health_status' THEN timestamp END) as health_status,
            argMax(CASE WHEN metric_name = 'ssd.available_spare' THEN value END,
                   CASE WHEN metric_name = 'ssd.available_spare' THEN timestamp END) as available_spare,
            argMax(CASE WHEN metric_name = 'ssd.available_spare_threshold' THEN value END,
                   CASE WHEN metric_name = 'ssd.available_spare_threshold' THEN timestamp END) as available_spare_threshold,
            argMax(CASE WHEN metric_name = 'ssd.power_cycles' THEN value END,
                   CASE WHEN metric_name = 'ssd.power_cycles' THEN timestamp END) as power_cycles,
            argMax(CASE WHEN metric_name = 'ssd.unsafe_shutdowns' THEN value END,
                   CASE WHEN metric_name = 'ssd.unsafe_shutdowns' THEN timestamp END) as unsafe_shutdowns,
            argMax(CASE WHEN metric_name = 'ssd.media_errors' THEN value END,
                   CASE WHEN metric_name = 'ssd.media_errors' THEN timestamp END) as media_errors,
            argMax(CASE WHEN metric_name = 'ssd.info' THEN attributes['serial_number'] END,
                   CASE WHEN metric_name = 'ssd.info' THEN timestamp END) as serial_number,
            argMax(CASE WHEN metric_name = 'ssd.info' THEN attributes['firmware_version'] END,
                   CASE WHEN metric_name = 'ssd.info' THEN timestamp END) as firmware_version
        FROM otel_metrics
        WHERE resource_attributes['hostname'] = %s
        AND attributes['device'] = %s
        AND metric_name IN ('ssd.temperature', 'ssd.power_on_hours', 'ssd.wear_leveling', 'ssd.health_status',
                           'ssd.available_spare', 'ssd.available_spare_threshold', 'ssd.power_cycles',
                           'ssd.unsafe_shutdowns', 'ssd.media_errors', 'ssd.info')
        GROUP BY hostname, device, model
        """

        current_stats = client.query(current_query, [hostname, device]).result_rows

        if not current_stats:
            return jsonify({'error': 'SSD not found'}), 404

        # Get temperature statistics (daily, weekly, monthly max)
        temp_stats_query = """
        SELECT
            MAX(CASE WHEN timestamp >= today() THEN value END) as max_temp_today,
            MAX(CASE WHEN timestamp >= today() - INTERVAL 7 DAY THEN value END) as max_temp_week,
            MAX(CASE WHEN timestamp >= today() - INTERVAL 30 DAY THEN value END) as max_temp_month,
            MIN(CASE WHEN timestamp >= today() - INTERVAL 30 DAY THEN value END) as min_temp_month,
            AVG(CASE WHEN timestamp >= today() - INTERVAL 7 DAY THEN value END) as avg_temp_week
        FROM otel_metrics
        WHERE resource_attributes['hostname'] = %s
        AND attributes['device'] = %s
        AND metric_name = 'ssd.temperature'
        """

        temp_stats = client.query(temp_stats_query, [hostname, device]).result_rows

        # Get recent temperature history for chart (last 7 days)
        temp_history_query = """
        SELECT
            timestamp,
            value as temperature
        FROM otel_metrics
        WHERE resource_attributes['hostname'] = %s
        AND attributes['device'] = %s
        AND metric_name = 'ssd.temperature'
        AND timestamp >= now() - INTERVAL 7 DAY
        ORDER BY timestamp
        """

        temp_history = client.query(temp_history_query, [hostname, device]).result_rows

        # Get wear level history
        wear_history_query = """
        SELECT
            timestamp,
            value as wear_level
        FROM otel_metrics
        WHERE resource_attributes['hostname'] = %s
        AND attributes['device'] = %s
        AND metric_name = 'ssd.wear_leveling'
        AND timestamp >= now() - INTERVAL 30 DAY
        ORDER BY timestamp
        """

        wear_history = client.query(wear_history_query, [hostname, device]).result_rows

        # Format response
        current = current_stats[0]
        temps = temp_stats[0] if temp_stats else [None] * 5

        response = {
            'drive_info': {
                'hostname': current[0],
                'device': current[1],
                'model': current[2],
                'last_update': current[3].isoformat() if current[3] else None,
                'current_temperature': current[4],
                'power_on_hours': current[5],
                'wear_level': current[6],
                'health_status': current[7],
                'available_spare': current[8],
                'available_spare_threshold': current[9],
                'power_cycles': current[10],
                'unsafe_shutdowns': current[11],
                'media_errors': current[12],
                'serial_number': current[13],
                'firmware_version': current[14]
            },
            'temperature_stats': {
                'max_today': temps[0],
                'max_week': temps[1],
                'max_month': temps[2],
                'min_month': temps[3],
                'avg_week': round(temps[4], 1) if temps[4] else None
            },
            'temperature_history': [
                {'timestamp': row[0].isoformat(), 'temperature': row[1]}
                for row in temp_history
            ],
            'wear_history': [
                {'timestamp': row[0].isoformat(), 'wear_level': row[1]}
                for row in wear_history
            ]
        }

        return jsonify(response)

    except Exception as e:
        logger.error(f"Failed to get SSD details: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/ssd/<hostname>/<device>')
def ssd_detail_page(hostname, device):
    """Render detailed SSD stats page"""
    return render_template('ssd_detail.html', hostname=hostname, device=device)

@app.route('/api/ssd/temperature-stats')
def get_ssd_temperature_stats():
    """Get temperature statistics for all SSDs"""
    client = get_clickhouse_client()
    if not client:
        return jsonify({'error': 'Database connection failed'}), 500

    try:
        query = """
        SELECT
            resource_attributes['hostname'] as hostname,
            attributes['device'] as device,
            attributes['model'] as model,
            MAX(CASE WHEN timestamp >= today() THEN value END) as max_temp_today,
            MAX(CASE WHEN timestamp >= today() - INTERVAL 7 DAY THEN value END) as max_temp_week,
            MAX(CASE WHEN timestamp >= today() - INTERVAL 30 DAY THEN value END) as max_temp_month,
            argMax(value, timestamp) as current_temp,
            MAX(timestamp) as last_update
        FROM otel_metrics
        WHERE metric_name = 'ssd.temperature'
        AND timestamp >= today() - INTERVAL 30 DAY
        GROUP BY hostname, device, model
        ORDER BY hostname, device
        """

        result = client.query(query).result_rows

        drives = []
        for row in result:
            drives.append({
                'hostname': row[0],
                'device': row[1],
                'model': row[2],
                'max_temp_today': row[3],
                'max_temp_week': row[4],
                'max_temp_month': row[5],
                'current_temp': row[6],
                'last_update': row[7].isoformat() if row[7] else None
            })

        return jsonify(drives)

    except Exception as e:
        logger.error(f"Failed to get temperature stats: {e}")
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    # Development server
    app.run(host='0.0.0.0', port=5000, debug=True)