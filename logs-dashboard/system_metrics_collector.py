#!/usr/bin/env python3
"""
System Metrics and SSD Data Collector
Collects system metrics (CPU, memory, disk, network) and SSD health data
"""

import os
import time
import json
import psutil
import subprocess
import logging
import clickhouse_connect
from datetime import datetime
import socket

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ClickHouse configuration
CLICKHOUSE_HOST = 'localhost'
CLICKHOUSE_PORT = 8123
CLICKHOUSE_USER = 'default'
CLICKHOUSE_PASSWORD = 'clickhouse'
CLICKHOUSE_DATABASE = 'logs_db'

def get_clickhouse_client():
    """Create ClickHouse client connection"""
    try:
        client = clickhouse_connect.get_client(
            host=CLICKHOUSE_HOST,
            port=CLICKHOUSE_PORT,
            username=CLICKHOUSE_USER,
            password=CLICKHOUSE_PASSWORD,
            database=CLICKHOUSE_DATABASE,
            connect_timeout=30,
            send_receive_timeout=60
        )
        return client
    except Exception as e:
        logger.error(f"Failed to connect to ClickHouse: {e}")
        return None

def get_hostname():
    """Get system hostname"""
    return socket.gethostname()

def collect_system_metrics():
    """Collect system performance metrics"""
    hostname = get_hostname()
    timestamp = datetime.now()

    metrics = []

    try:
        # CPU metrics
        cpu_percent = psutil.cpu_percent(interval=1)
        cpu_count = psutil.cpu_count()
        cpu_freq = psutil.cpu_freq()

        metrics.append({
            'metric_name': 'system.cpu.utilization',
            'timestamp': timestamp,
            'value': cpu_percent,
            'unit': 'percent',
            'attributes': {'type': 'total'},
            'resource_attributes': {'hostname': hostname, 'service.name': 'system-monitor'},
            'scope_name': 'system-collector',
            'scope_version': '1.0'
        })

        metrics.append({
            'metric_name': 'system.cpu.count',
            'timestamp': timestamp,
            'value': cpu_count,
            'unit': 'cores',
            'attributes': {'type': 'logical'},
            'resource_attributes': {'hostname': hostname, 'service.name': 'system-monitor'},
            'scope_name': 'system-collector',
            'scope_version': '1.0'
        })

        if cpu_freq:
            metrics.append({
                'metric_name': 'system.cpu.frequency',
                'timestamp': timestamp,
                'value': cpu_freq.current,
                'unit': 'MHz',
                'attributes': {'type': 'current'},
                'resource_attributes': {'hostname': hostname, 'service.name': 'system-monitor'},
                'scope_name': 'system-collector',
                'scope_version': '1.0'
            })

        # Memory metrics
        memory = psutil.virtual_memory()
        metrics.append({
            'metric_name': 'system.memory.utilization',
            'timestamp': timestamp,
            'value': memory.percent,
            'unit': 'percent',
            'attributes': {'type': 'used'},
            'resource_attributes': {'hostname': hostname, 'service.name': 'system-monitor'},
            'scope_name': 'system-collector',
            'scope_version': '1.0'
        })

        metrics.append({
            'metric_name': 'system.memory.usage',
            'timestamp': timestamp,
            'value': memory.used,
            'unit': 'bytes',
            'attributes': {'state': 'used'},
            'resource_attributes': {'hostname': hostname, 'service.name': 'system-monitor'},
            'scope_name': 'system-collector',
            'scope_version': '1.0'
        })

        metrics.append({
            'metric_name': 'system.memory.usage',
            'timestamp': timestamp,
            'value': memory.available,
            'unit': 'bytes',
            'attributes': {'state': 'available'},
            'resource_attributes': {'hostname': hostname, 'service.name': 'system-monitor'},
            'scope_name': 'system-collector',
            'scope_version': '1.0'
        })

        # Disk metrics
        disk_usage = psutil.disk_usage('/')
        disk_percent = (disk_usage.used / disk_usage.total) * 100

        metrics.append({
            'metric_name': 'system.filesystem.utilization',
            'timestamp': timestamp,
            'value': disk_percent,
            'unit': 'percent',
            'attributes': {'device': '/', 'type': 'used'},
            'resource_attributes': {'hostname': hostname, 'service.name': 'system-monitor'},
            'scope_name': 'system-collector',
            'scope_version': '1.0'
        })

        metrics.append({
            'metric_name': 'system.filesystem.usage',
            'timestamp': timestamp,
            'value': disk_usage.used,
            'unit': 'bytes',
            'attributes': {'device': '/', 'state': 'used'},
            'resource_attributes': {'hostname': hostname, 'service.name': 'system-monitor'},
            'scope_name': 'system-collector',
            'scope_version': '1.0'
        })

        # Network metrics
        network_io = psutil.net_io_counters()
        metrics.append({
            'metric_name': 'system.network.io',
            'timestamp': timestamp,
            'value': network_io.bytes_sent,
            'unit': 'bytes',
            'attributes': {'direction': 'transmit'},
            'resource_attributes': {'hostname': hostname, 'service.name': 'system-monitor'},
            'scope_name': 'system-collector',
            'scope_version': '1.0'
        })

        metrics.append({
            'metric_name': 'system.network.io',
            'timestamp': timestamp,
            'value': network_io.bytes_recv,
            'unit': 'bytes',
            'attributes': {'direction': 'receive'},
            'resource_attributes': {'hostname': hostname, 'service.name': 'system-monitor'},
            'scope_name': 'system-collector',
            'scope_version': '1.0'
        })

    except Exception as e:
        logger.error(f"Error collecting system metrics: {e}")

    return metrics

def get_ssd_devices():
    """Get list of SSD devices"""
    ssd_devices = []
    try:
        # Get all block devices
        result = subprocess.run(['lsblk', '-d', '-o', 'NAME,ROTA'],
                              capture_output=True, text=True, check=True)

        for line in result.stdout.strip().split('\n')[1:]:  # Skip header
            parts = line.split()
            if len(parts) >= 2:
                name, rota = parts[0], parts[1]
                # ROTA=0 means SSD (non-rotating)
                if rota == '0' and not name.startswith('loop'):
                    ssd_devices.append(f"/dev/{name}")
    except Exception as e:
        logger.error(f"Error getting SSD devices: {e}")

    return ssd_devices

def collect_ssd_metrics():
    """Collect SSD health and performance metrics"""
    hostname = get_hostname()
    timestamp = datetime.now()

    metrics = []
    ssd_devices = get_ssd_devices()

    for device in ssd_devices:
        try:
            # Get SMART data
            result = subprocess.run(['smartctl', '-A', '-j', device],
                                  capture_output=True, text=True)

            if result.returncode == 0:
                smart_data = json.loads(result.stdout)

                device_name = device.split('/')[-1]
                model_name = smart_data.get('model_name', 'Unknown')

                # Temperature
                temp_attrs = [190, 194]  # Common temperature attribute IDs
                temperature = None
                for attr_id in temp_attrs:
                    if 'ata_smart_attributes' in smart_data:
                        for attr in smart_data['ata_smart_attributes']['table']:
                            if attr['id'] == attr_id:
                                temperature = attr['raw']['value']
                                break
                    if temperature:
                        break

                if temperature:
                    metrics.append({
                        'metric_name': 'ssd.temperature',
                        'timestamp': timestamp,
                        'value': float(temperature),
                        'unit': 'celsius',
                        'attributes': {'device': device_name, 'model': model_name},
                        'resource_attributes': {'hostname': hostname, 'service.name': 'ssd-monitor'},
                        'scope_name': 'ssd-collector',
                        'scope_version': '1.0'
                    })

                # Power on hours
                power_on_hours = None
                if 'ata_smart_attributes' in smart_data:
                    for attr in smart_data['ata_smart_attributes']['table']:
                        if attr['id'] == 9:  # Power on hours
                            power_on_hours = attr['raw']['value']
                            break

                if power_on_hours:
                    metrics.append({
                        'metric_name': 'ssd.power_on_hours',
                        'timestamp': timestamp,
                        'value': float(power_on_hours),
                        'unit': 'hours',
                        'attributes': {'device': device_name, 'model': model_name},
                        'resource_attributes': {'hostname': hostname, 'service.name': 'ssd-monitor'},
                        'scope_name': 'ssd-collector',
                        'scope_version': '1.0'
                    })

                # Wear leveling count
                wear_leveling = None
                if 'ata_smart_attributes' in smart_data:
                    for attr in smart_data['ata_smart_attributes']['table']:
                        if attr['id'] in [177, 233, 202]:  # Common wear leveling attributes
                            # Use normalized value for wear percentage
                            wear_leveling = 100 - attr['value']  # Convert to wear percentage
                            break

                if wear_leveling is not None:
                    metrics.append({
                        'metric_name': 'ssd.wear_leveling',
                        'timestamp': timestamp,
                        'value': float(wear_leveling),
                        'unit': 'percent',
                        'attributes': {'device': device_name, 'model': model_name},
                        'resource_attributes': {'hostname': hostname, 'service.name': 'ssd-monitor'},
                        'scope_name': 'ssd-collector',
                        'scope_version': '1.0'
                    })

                # Health status
                health_status = smart_data.get('smart_status', {}).get('passed', False)
                metrics.append({
                    'metric_name': 'ssd.health_status',
                    'timestamp': timestamp,
                    'value': 1.0 if health_status else 0.0,
                    'unit': 'boolean',
                    'attributes': {'device': device_name, 'model': model_name, 'status': 'PASSED' if health_status else 'FAILED'},
                    'resource_attributes': {'hostname': hostname, 'service.name': 'ssd-monitor'},
                    'scope_name': 'ssd-collector',
                    'scope_version': '1.0'
                })

        except Exception as e:
            logger.error(f"Error collecting SSD metrics for {device}: {e}")

    return metrics

def insert_metrics_to_clickhouse(metrics):
    """Insert metrics into ClickHouse"""
    if not metrics:
        return

    client = get_clickhouse_client()
    if not client:
        logger.error("Cannot connect to ClickHouse")
        return

    try:
        # Convert metrics to table format
        data = []
        for metric in metrics:
            data.append([
                metric['metric_name'],
                metric['timestamp'],
                metric['value'],
                metric['unit'],
                metric['attributes'],
                metric['resource_attributes'],
                metric['scope_name'],
                metric['scope_version']
            ])

        # Insert into otel_metrics table
        client.insert('otel_metrics', data,
                     column_names=['metric_name', 'timestamp', 'value', 'unit',
                                 'attributes', 'resource_attributes', 'scope_name', 'scope_version'])

        logger.info(f"Inserted {len(metrics)} metrics into ClickHouse")

    except Exception as e:
        logger.error(f"Failed to insert metrics into ClickHouse: {e}")
    finally:
        if client:
            client.close()

def main():
    """Main collection function"""
    logger.info("Starting metrics collection...")

    # Collect all metrics
    all_metrics = []

    # System metrics
    system_metrics = collect_system_metrics()
    all_metrics.extend(system_metrics)
    logger.info(f"Collected {len(system_metrics)} system metrics")

    # SSD metrics
    ssd_metrics = collect_ssd_metrics()
    all_metrics.extend(ssd_metrics)
    logger.info(f"Collected {len(ssd_metrics)} SSD metrics")

    # Insert to ClickHouse
    if all_metrics:
        insert_metrics_to_clickhouse(all_metrics)
        logger.info(f"Total metrics collected: {len(all_metrics)}")
    else:
        logger.warning("No metrics collected")

if __name__ == '__main__':
    main()