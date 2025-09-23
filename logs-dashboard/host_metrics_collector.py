#!/usr/bin/env python3
"""
Host Metrics Collector for ClickHouse
Collects system metrics and SSD drive metrics from hosts and sends to ClickHouse
"""

import json
import time
import socket
import subprocess
import re
import psutil
import clickhouse_connect
from datetime import datetime
import logging
import threading
import requests
from pathlib import Path

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuration
CLICKHOUSE_HOST = 'logs.gw.lo'
CLICKHOUSE_PORT = 8123
CLICKHOUSE_USER = 'default'
CLICKHOUSE_PASSWORD = 'clickhouse'
CLICKHOUSE_DATABASE = 'logs_db'

def get_hostname():
    """Get the current hostname"""
    return socket.gethostname()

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

def collect_system_metrics():
    """Collect basic system metrics"""
    hostname = get_hostname()
    timestamp = datetime.now()

    metrics = []

    try:
        # CPU metrics
        cpu_percent = psutil.cpu_percent(interval=1)
        cpu_count = psutil.cpu_count()
        load_avg = psutil.getloadavg()

        metrics.extend([
            {
                'timestamp': timestamp,
                'metric_name': 'system.cpu.usage_percent',
                'value': cpu_percent,
                'unit': 'percent',
                'attributes': {'hostname': hostname, 'metric_type': 'gauge'},
                'resource_attributes': {'service.name': 'system-metrics', 'hostname': hostname},
                'scope_name': 'host-collector',
                'scope_version': '1.0'
            },
            {
                'timestamp': timestamp,
                'metric_name': 'system.cpu.count',
                'value': cpu_count,
                'unit': 'count',
                'attributes': {'hostname': hostname, 'metric_type': 'gauge'},
                'resource_attributes': {'service.name': 'system-metrics', 'hostname': hostname},
                'scope_name': 'host-collector',
                'scope_version': '1.0'
            },
            {
                'timestamp': timestamp,
                'metric_name': 'system.load.1min',
                'value': load_avg[0],
                'unit': 'load',
                'attributes': {'hostname': hostname, 'metric_type': 'gauge'},
                'resource_attributes': {'service.name': 'system-metrics', 'hostname': hostname},
                'scope_name': 'host-collector',
                'scope_version': '1.0'
            },
            {
                'timestamp': timestamp,
                'metric_name': 'system.load.5min',
                'value': load_avg[1],
                'unit': 'load',
                'attributes': {'hostname': hostname, 'metric_type': 'gauge'},
                'resource_attributes': {'service.name': 'system-metrics', 'hostname': hostname},
                'scope_name': 'host-collector',
                'scope_version': '1.0'
            },
            {
                'timestamp': timestamp,
                'metric_name': 'system.load.15min',
                'value': load_avg[2],
                'unit': 'load',
                'attributes': {'hostname': hostname, 'metric_type': 'gauge'},
                'resource_attributes': {'service.name': 'system-metrics', 'hostname': hostname},
                'scope_name': 'host-collector',
                'scope_version': '1.0'
            }
        ])

        # Memory metrics
        memory = psutil.virtual_memory()
        swap = psutil.swap_memory()

        metrics.extend([
            {
                'timestamp': timestamp,
                'metric_name': 'system.memory.usage_percent',
                'value': memory.percent,
                'unit': 'percent',
                'attributes': {'hostname': hostname, 'metric_type': 'gauge'},
                'resource_attributes': {'service.name': 'system-metrics', 'hostname': hostname},
                'scope_name': 'host-collector',
                'scope_version': '1.0'
            },
            {
                'timestamp': timestamp,
                'metric_name': 'system.memory.total_bytes',
                'value': memory.total,
                'unit': 'bytes',
                'attributes': {'hostname': hostname, 'metric_type': 'gauge'},
                'resource_attributes': {'service.name': 'system-metrics', 'hostname': hostname},
                'scope_name': 'host-collector',
                'scope_version': '1.0'
            },
            {
                'timestamp': timestamp,
                'metric_name': 'system.memory.used_bytes',
                'value': memory.used,
                'unit': 'bytes',
                'attributes': {'hostname': hostname, 'metric_type': 'gauge'},
                'resource_attributes': {'service.name': 'system-metrics', 'hostname': hostname},
                'scope_name': 'host-collector',
                'scope_version': '1.0'
            },
            {
                'timestamp': timestamp,
                'metric_name': 'system.swap.usage_percent',
                'value': swap.percent,
                'unit': 'percent',
                'attributes': {'hostname': hostname, 'metric_type': 'gauge'},
                'resource_attributes': {'service.name': 'system-metrics', 'hostname': hostname},
                'scope_name': 'host-collector',
                'scope_version': '1.0'
            }
        ])

        # Disk usage metrics
        for partition in psutil.disk_partitions():
            if partition.mountpoint == '/' or partition.mountpoint.startswith('/'):
                try:
                    usage = psutil.disk_usage(partition.mountpoint)
                    metrics.extend([
                        {
                            'timestamp': timestamp,
                            'metric_name': 'system.disk.usage_percent',
                            'value': (usage.used / usage.total) * 100,
                            'unit': 'percent',
                            'attributes': {'hostname': hostname, 'mountpoint': partition.mountpoint, 'device': partition.device, 'metric_type': 'gauge'},
                            'resource_attributes': {'service.name': 'system-metrics', 'hostname': hostname},
                            'scope_name': 'host-collector',
                            'scope_version': '1.0'
                        },
                        {
                            'timestamp': timestamp,
                            'metric_name': 'system.disk.total_bytes',
                            'value': usage.total,
                            'unit': 'bytes',
                            'attributes': {'hostname': hostname, 'mountpoint': partition.mountpoint, 'device': partition.device, 'metric_type': 'gauge'},
                            'resource_attributes': {'service.name': 'system-metrics', 'hostname': hostname},
                            'scope_name': 'host-collector',
                            'scope_version': '1.0'
                        },
                        {
                            'timestamp': timestamp,
                            'metric_name': 'system.disk.used_bytes',
                            'value': usage.used,
                            'unit': 'bytes',
                            'attributes': {'hostname': hostname, 'mountpoint': partition.mountpoint, 'device': partition.device, 'metric_type': 'gauge'},
                            'resource_attributes': {'service.name': 'system-metrics', 'hostname': hostname},
                            'scope_name': 'host-collector',
                            'scope_version': '1.0'
                        }
                    ])
                except PermissionError:
                    continue

        # Network metrics
        network = psutil.net_io_counters()
        if network:
            metrics.extend([
                {
                    'timestamp': timestamp,
                    'metric_name': 'system.network.bytes_sent',
                    'value': network.bytes_sent,
                    'unit': 'bytes',
                    'attributes': {'hostname': hostname, 'metric_type': 'counter'},
                    'resource_attributes': {'service.name': 'system-metrics', 'hostname': hostname},
                    'scope_name': 'host-collector',
                    'scope_version': '1.0'
                },
                {
                    'timestamp': timestamp,
                    'metric_name': 'system.network.bytes_recv',
                    'value': network.bytes_recv,
                    'unit': 'bytes',
                    'attributes': {'hostname': hostname, 'metric_type': 'counter'},
                    'resource_attributes': {'service.name': 'system-metrics', 'hostname': hostname},
                    'scope_name': 'host-collector',
                    'scope_version': '1.0'
                },
                {
                    'timestamp': timestamp,
                    'metric_name': 'system.network.packets_sent',
                    'value': network.packets_sent,
                    'unit': 'packets',
                    'attributes': {'hostname': hostname, 'metric_type': 'counter'},
                    'resource_attributes': {'service.name': 'system-metrics', 'hostname': hostname},
                    'scope_name': 'host-collector',
                    'scope_version': '1.0'
                },
                {
                    'timestamp': timestamp,
                    'metric_name': 'system.network.packets_recv',
                    'value': network.packets_recv,
                    'unit': 'packets',
                    'attributes': {'hostname': hostname, 'metric_type': 'counter'},
                    'resource_attributes': {'service.name': 'system-metrics', 'hostname': hostname},
                    'scope_name': 'host-collector',
                    'scope_version': '1.0'
                }
            ])

        logger.info(f"Collected {len(metrics)} system metrics from {hostname}")
        return metrics

    except Exception as e:
        logger.error(f"Failed to collect system metrics: {e}")
        return []

def get_ssd_devices():
    """Get list of SSD devices"""
    try:
        # Get block devices that are SSDs
        result = subprocess.run(['lsblk', '-d', '-o', 'NAME,ROTA'],
                               capture_output=True, text=True)

        ssd_devices = []
        for line in result.stdout.strip().split('\n')[1:]:  # Skip header
            parts = line.split()
            if len(parts) >= 2:
                device = parts[0]
                rota = parts[1]  # 0 = SSD, 1 = HDD
                if rota == '0':
                    ssd_devices.append(f'/dev/{device}')

        return ssd_devices
    except Exception as e:
        logger.error(f"Failed to get SSD devices: {e}")
        return []

def get_smart_data(device):
    """Get SMART data for a device using smartctl"""
    try:
        result = subprocess.run(['smartctl', '-A', '-j', device],
                               capture_output=True, text=True)

        if result.returncode != 0:
            logger.warning(f"smartctl failed for {device}: {result.stderr}")
            return {}

        smart_data = json.loads(result.stdout)
        return smart_data

    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse SMART JSON for {device}: {e}")
        return {}
    except Exception as e:
        logger.error(f"Failed to get SMART data for {device}: {e}")
        return {}

def collect_ssd_metrics():
    """Collect SSD-specific metrics including SMART data"""
    hostname = get_hostname()
    timestamp = datetime.now()
    metrics = []

    try:
        ssd_devices = get_ssd_devices()
        logger.info(f"Found SSD devices: {ssd_devices}")

        for device in ssd_devices:
            device_name = device.split('/')[-1]

            # Get basic disk I/O stats
            try:
                disk_io = psutil.disk_io_counters(perdisk=True).get(device_name)
                if disk_io:
                    metrics.extend([
                        {
                            'timestamp': timestamp,
                            'metric_name': 'ssd.io.read_bytes',
                            'value': disk_io.read_bytes,
                            'unit': 'bytes',
                            'attributes': {'hostname': hostname, 'device': device, 'device_name': device_name, 'metric_type': 'counter'},
                            'resource_attributes': {'service.name': 'ssd-metrics', 'hostname': hostname},
                            'scope_name': 'host-collector',
                            'scope_version': '1.0'
                        },
                        {
                            'timestamp': timestamp,
                            'metric_name': 'ssd.io.write_bytes',
                            'value': disk_io.write_bytes,
                            'unit': 'bytes',
                            'attributes': {'hostname': hostname, 'device': device, 'device_name': device_name, 'metric_type': 'counter'},
                            'resource_attributes': {'service.name': 'ssd-metrics', 'hostname': hostname},
                            'scope_name': 'host-collector',
                            'scope_version': '1.0'
                        },
                        {
                            'timestamp': timestamp,
                            'metric_name': 'ssd.io.read_count',
                            'value': disk_io.read_count,
                            'unit': 'operations',
                            'attributes': {'hostname': hostname, 'device': device, 'device_name': device_name, 'metric_type': 'counter'},
                            'resource_attributes': {'service.name': 'ssd-metrics', 'hostname': hostname},
                            'scope_name': 'host-collector',
                            'scope_version': '1.0'
                        },
                        {
                            'timestamp': timestamp,
                            'metric_name': 'ssd.io.write_count',
                            'value': disk_io.write_count,
                            'unit': 'operations',
                            'attributes': {'hostname': hostname, 'device': device, 'device_name': device_name, 'metric_type': 'counter'},
                            'resource_attributes': {'service.name': 'ssd-metrics', 'hostname': hostname},
                            'scope_name': 'host-collector',
                            'scope_version': '1.0'
                        },
                        {
                            'timestamp': timestamp,
                            'metric_name': 'ssd.io.read_time_ms',
                            'value': disk_io.read_time,
                            'unit': 'milliseconds',
                            'attributes': {'hostname': hostname, 'device': device, 'device_name': device_name, 'metric_type': 'counter'},
                            'resource_attributes': {'service.name': 'ssd-metrics', 'hostname': hostname},
                            'scope_name': 'host-collector',
                            'scope_version': '1.0'
                        },
                        {
                            'timestamp': timestamp,
                            'metric_name': 'ssd.io.write_time_ms',
                            'value': disk_io.write_time,
                            'unit': 'milliseconds',
                            'attributes': {'hostname': hostname, 'device': device, 'device_name': device_name, 'metric_type': 'counter'},
                            'resource_attributes': {'service.name': 'ssd-metrics', 'hostname': hostname},
                            'scope_name': 'host-collector',
                            'scope_version': '1.0'
                        }
                    ])
            except Exception as e:
                logger.warning(f"Failed to get I/O stats for {device}: {e}")

            # Get SMART data
            smart_data = get_smart_data(device)
            if smart_data and 'ata_smart_attributes' in smart_data:
                table = smart_data['ata_smart_attributes']['table']

                # Key SMART attributes for SSDs
                smart_metrics = {
                    5: 'reallocated_sector_count',      # Reallocated Sectors Count
                    9: 'power_on_hours',                # Power-On Hours
                    12: 'power_cycle_count',            # Power Cycle Count
                    173: 'wear_leveling_count',         # Wear Leveling Count
                    174: 'unexpected_power_loss',       # Unexpected Power Loss Count
                    177: 'wear_range_delta',            # Wear Range Delta
                    183: 'sata_downshift_count',        # SATA Downshift Error Count
                    184: 'end_to_end_error',            # End-to-End Error Detection Count
                    187: 'reported_uncorrect',          # Reported Uncorrectable Errors
                    194: 'temperature_celsius',         # Temperature
                    195: 'hardware_ecc_recovered',      # Hardware ECC Recovered
                    196: 'reallocation_event_count',    # Reallocation Event Count
                    197: 'current_pending_sector',      # Current Pending Sector Count
                    198: 'offline_uncorrectable',       # Offline Uncorrectable
                    199: 'udma_crc_error_count',        # UltraDMA CRC Error Count
                    231: 'ssd_life_left',               # SSD Life Left
                    233: 'media_wearout_indicator',     # Media Wearout Indicator
                    241: 'total_lbas_written',          # Total LBAs Written
                    242: 'total_lbas_read',             # Total LBAs Read
                }

                for attr in table:
                    attr_id = attr.get('id')
                    if attr_id in smart_metrics:
                        attr_name = smart_metrics[attr_id]
                        raw_value = attr.get('raw', {}).get('value', 0)
                        normalized_value = attr.get('value', 0)

                        # Add both raw and normalized values
                        metrics.extend([
                            {
                                'timestamp': timestamp,
                                'metric_name': f'ssd.smart.{attr_name}_raw',
                                'value': float(raw_value),
                                'unit': 'raw',
                                'attributes': {'hostname': hostname, 'device': device, 'device_name': device_name, 'smart_id': str(attr_id), 'metric_type': 'gauge'},
                                'resource_attributes': {'service.name': 'ssd-metrics', 'hostname': hostname},
                                'scope_name': 'host-collector',
                                'scope_version': '1.0'
                            },
                            {
                                'timestamp': timestamp,
                                'metric_name': f'ssd.smart.{attr_name}_normalized',
                                'value': float(normalized_value),
                                'unit': 'normalized',
                                'attributes': {'hostname': hostname, 'device': device, 'device_name': device_name, 'smart_id': str(attr_id), 'metric_type': 'gauge'},
                                'resource_attributes': {'service.name': 'ssd-metrics', 'hostname': hostname},
                                'scope_name': 'host-collector',
                                'scope_version': '1.0'
                            }
                        ])

        logger.info(f"Collected {len(metrics)} SSD metrics from {len(ssd_devices)} devices on {hostname}")
        return metrics

    except Exception as e:
        logger.error(f"Failed to collect SSD metrics: {e}")
        return []

def send_metrics_to_clickhouse(metrics):
    """Send metrics to ClickHouse"""
    if not metrics:
        return

    client = get_clickhouse_client()
    if not client:
        logger.error("Cannot connect to ClickHouse")
        return

    try:
        client.insert('otel_metrics', metrics)
        logger.info(f"Successfully sent {len(metrics)} metrics to ClickHouse")
    except Exception as e:
        logger.error(f"Failed to send metrics to ClickHouse: {e}")

def main():
    """Main collection loop"""
    logger.info(f"Starting metrics collector on {get_hostname()}")

    # Install smartmontools if not present
    try:
        subprocess.run(['which', 'smartctl'], check=True, capture_output=True)
    except subprocess.CalledProcessError:
        logger.info("Installing smartmontools...")
        try:
            subprocess.run(['apt-get', 'update'], check=True)
            subprocess.run(['apt-get', 'install', '-y', 'smartmontools'], check=True)
        except Exception as e:
            logger.error(f"Failed to install smartmontools: {e}")

    while True:
        try:
            # Collect all metrics
            all_metrics = []

            # System metrics
            system_metrics = collect_system_metrics()
            all_metrics.extend(system_metrics)

            # SSD metrics
            ssd_metrics = collect_ssd_metrics()
            all_metrics.extend(ssd_metrics)

            # Send to ClickHouse
            if all_metrics:
                send_metrics_to_clickhouse(all_metrics)

            # Wait before next collection (60 seconds)
            time.sleep(60)

        except KeyboardInterrupt:
            logger.info("Stopping metrics collector...")
            break
        except Exception as e:
            logger.error(f"Error in main loop: {e}")
            time.sleep(10)

if __name__ == '__main__':
    main()