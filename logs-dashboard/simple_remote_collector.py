#!/usr/bin/env python3
"""
Simple Remote Host Metrics Collector
Collects basic system metrics and sends to logs.gw.lo via HTTP API
"""

import time
import psutil
import requests
from datetime import datetime
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def get_hostname():
    """Get the hostname of the current machine"""
    import subprocess
    try:
        result = subprocess.run(['hostname'], capture_output=True, text=True)
        return result.stdout.strip()
    except:
        return 'unknown'

def create_metric(metric_name, value, timestamp, hostname, unit='1', attributes=None):
    """Create a metric dictionary with the correct schema"""
    return {
        'metric_name': metric_name,
        'timestamp': timestamp.isoformat(),
        'value': value,
        'unit': unit,
        'attributes': attributes or {},
        'resource_attributes': {'hostname': hostname},
        'scope_name': 'host-metrics-collector',
        'scope_version': '1.0'
    }

def collect_metrics():
    """Collect basic system metrics"""
    hostname = get_hostname()
    timestamp = datetime.now()
    metrics = []

    try:
        # CPU metrics
        cpu_percent = psutil.cpu_percent(interval=1)
        metrics.append(create_metric('system.cpu.utilization', cpu_percent, timestamp, hostname, 'percent', {'state': 'used'}))

        # Memory metrics
        memory = psutil.virtual_memory()
        metrics.append(create_metric('system.memory.utilization', memory.percent, timestamp, hostname, 'percent'))
        metrics.append(create_metric('system.memory.usage', memory.used, timestamp, hostname, 'bytes', {'state': 'used'}))
        metrics.append(create_metric('system.memory.usage', memory.total, timestamp, hostname, 'bytes', {'state': 'total'}))

        # Disk usage (root filesystem)
        disk = psutil.disk_usage('/')
        disk_percent = (disk.used / disk.total) * 100
        metrics.append(create_metric('system.filesystem.utilization', disk_percent, timestamp, hostname, 'percent', {'device': '/', 'mountpoint': '/'}))

        # Network metrics
        network = psutil.net_io_counters()
        if network:
            metrics.append(create_metric('system.network.io', network.bytes_sent, timestamp, hostname, 'bytes', {'direction': 'transmit'}))
            metrics.append(create_metric('system.network.io', network.bytes_recv, timestamp, hostname, 'bytes', {'direction': 'receive'}))

        # Load average
        load_avg = psutil.getloadavg()
        if load_avg:
            metrics.append(create_metric('system.cpu.load_average.1m', load_avg[0], timestamp, hostname, '1'))
            metrics.append(create_metric('system.cpu.load_average.5m', load_avg[1], timestamp, hostname, '1'))
            metrics.append(create_metric('system.cpu.load_average.15m', load_avg[2], timestamp, hostname, '1'))

    except Exception as e:
        logger.error(f"Error collecting metrics: {e}")

    return metrics

def send_metrics_to_dashboard(metrics):
    """Send metrics to logs.gw.lo dashboard via HTTP API"""
    if not metrics:
        return False

    try:
        api_url = 'http://logs.gw.lo:8080/api/metrics/ingest'
        payload = {'metrics': metrics}

        response = requests.post(api_url, json=payload, timeout=30)
        response.raise_for_status()

        logger.info(f"Successfully sent {len(metrics)} metrics via HTTP API")
        return True

    except Exception as e:
        logger.error(f"Failed to send metrics: {e}")
        return False

def main():
    """Main collection loop"""
    hostname = get_hostname()
    logger.info(f"Starting simple metrics collector on {hostname}")

    while True:
        try:
            # Collect metrics
            metrics = collect_metrics()
            logger.info(f"Collected {len(metrics)} metrics from {hostname}")

            # Send metrics
            if metrics:
                send_metrics_to_dashboard(metrics)
            else:
                logger.warning("No metrics collected")

            # Wait before next collection
            time.sleep(60)  # Collect every minute

        except KeyboardInterrupt:
            logger.info("Stopping metrics collector...")
            break
        except Exception as e:
            logger.error(f"Error in main loop: {e}")
            time.sleep(10)  # Wait before retrying

if __name__ == '__main__':
    main()