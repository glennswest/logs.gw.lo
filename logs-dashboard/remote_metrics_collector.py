#!/usr/bin/env python3
"""
Remote Host Metrics Collector
Collects system and SSD metrics from remote hosts and sends to logs.gw.lo via HTTP API
"""

import time
import os
import subprocess
import json
import re
import psutil
import requests
from datetime import datetime
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def get_hostname():
    """Get the hostname of the current machine"""
    try:
        result = subprocess.run(['hostname'], capture_output=True, text=True)
        return result.stdout.strip()
    except:
        return 'unknown'

def create_metric(metric_name, value, timestamp, hostname, unit='1', attributes=None, resource_attributes=None):
    """Create a metric dictionary with the correct schema"""
    base_attributes = attributes or {}
    base_resource_attributes = resource_attributes or {}
    base_resource_attributes['hostname'] = hostname

    return {
        'metric_name': metric_name,
        'timestamp': timestamp.isoformat(),
        'value': value,
        'unit': unit,
        'attributes': base_attributes,
        'resource_attributes': base_resource_attributes,
        'scope_name': 'host-metrics-collector',
        'scope_version': '1.0'
    }

def collect_system_metrics():
    """Collect system metrics (CPU, memory, disk, network)"""
    hostname = get_hostname()
    timestamp = datetime.now()
    metrics = []

    try:
        # CPU metrics
        cpu_percent = psutil.cpu_percent(interval=1)
        cpu_count = psutil.cpu_count()
        cpu_freq = psutil.cpu_freq()

        metrics.append(create_metric('system.cpu.utilization', cpu_percent, timestamp, hostname, 'percent', {'state': 'used'}))
        metrics.append(create_metric('system.cpu.count', cpu_count, timestamp, hostname, 'cores'))

        if cpu_freq:
            metrics.append({
                'metric_name': 'system.cpu.frequency',
                'value': cpu_freq.current,
                'timestamp': timestamp.isoformat(),
                'resource_attributes': {'hostname': hostname},
                'attributes': {'state': 'current'}
            })

        # Memory metrics
        memory = psutil.virtual_memory()
        metrics.append({
            'metric_name': 'system.memory.usage',
            'value': memory.total,
            'timestamp': timestamp.isoformat(),
            'resource_attributes': {'hostname': hostname},
            'attributes': {'state': 'total'}
        })

        metrics.append({
            'metric_name': 'system.memory.usage',
            'value': memory.used,
            'timestamp': timestamp.isoformat(),
            'resource_attributes': {'hostname': hostname},
            'attributes': {'state': 'used'}
        })

        metrics.append({
            'metric_name': 'system.memory.utilization',
            'value': memory.percent,
            'timestamp': timestamp.isoformat(),
            'resource_attributes': {'hostname': hostname},
            'attributes': {}
        })

        # Disk metrics
        for partition in psutil.disk_partitions():
            if partition.fstype:
                try:
                    usage = psutil.disk_usage(partition.mountpoint)
                    metrics.append({
                        'metric_name': 'system.filesystem.usage',
                        'value': usage.total,
                        'timestamp': timestamp.isoformat(),
                        'resource_attributes': {'hostname': hostname},
                        'attributes': {'device': partition.device, 'mountpoint': partition.mountpoint, 'state': 'total'}
                    })

                    metrics.append({
                        'metric_name': 'system.filesystem.usage',
                        'value': usage.used,
                        'timestamp': timestamp.isoformat(),
                        'resource_attributes': {'hostname': hostname},
                        'attributes': {'device': partition.device, 'mountpoint': partition.mountpoint, 'state': 'used'}
                    })

                    metrics.append({
                        'metric_name': 'system.filesystem.utilization',
                        'value': (usage.used / usage.total) * 100,
                        'timestamp': timestamp.isoformat(),
                        'resource_attributes': {'hostname': hostname},
                        'attributes': {'device': partition.device, 'mountpoint': partition.mountpoint}
                    })
                except:
                    continue

        # Network metrics
        network = psutil.net_io_counters()
        if network:
            metrics.append({
                'metric_name': 'system.network.io',
                'value': network.bytes_sent,
                'timestamp': timestamp.isoformat(),
                'resource_attributes': {'hostname': hostname},
                'attributes': {'direction': 'transmit'}
            })

            metrics.append({
                'metric_name': 'system.network.io',
                'value': network.bytes_recv,
                'timestamp': timestamp.isoformat(),
                'resource_attributes': {'hostname': hostname},
                'attributes': {'direction': 'receive'}
            })

    except Exception as e:
        logger.error(f"Error collecting system metrics: {e}")

    return metrics

def get_ssd_devices():
    """Get list of SSD devices"""
    devices = []
    try:
        # Get block devices
        result = subprocess.run(['lsblk', '-J'], capture_output=True, text=True)
        if result.returncode == 0:
            data = json.loads(result.stdout)
            for device in data.get('blockdevices', []):
                device_name = f"/dev/{device['name']}"
                # Check for NVMe, SSD, or typical SSD device names
                if any(x in device['name'] for x in ['nvme', 'ssd']) or device.get('rota') == False:
                    devices.append(device_name)
    except:
        # Fallback to simple detection
        for device_file in ['/dev/sda', '/dev/sdb', '/dev/sdc', '/dev/sdd', '/dev/nvme0n1', '/dev/nvme1n1']:
            if os.path.exists(device_file):
                devices.append(device_file)

    return devices

def get_smart_data(device):
    """Get SMART data for a device"""
    try:
        result = subprocess.run(['smartctl', '-A', device], capture_output=True, text=True, timeout=10)
        if result.returncode in [0, 4]:  # 0 = success, 4 = warning but data available
            return result.stdout
    except Exception as e:
        logger.warning(f"smartctl failed for {device}: {e}")
    return None

def parse_smart_attributes(smart_output):
    """Parse SMART attributes from smartctl output"""
    attributes = {}
    if not smart_output:
        return attributes

    lines = smart_output.split('\n')
    in_attributes_section = False

    for line in lines:
        if 'ID# ATTRIBUTE_NAME' in line:
            in_attributes_section = True
            continue

        if in_attributes_section and line.strip():
            # Parse attribute line
            parts = line.split()
            if len(parts) >= 10 and parts[0].isdigit():
                attr_id = int(parts[0])
                attr_name = parts[1]
                raw_value = parts[9]

                # Map common attributes
                if attr_name == 'Temperature_Celsius' or 'Temperature' in attr_name:
                    try:
                        attributes['temperature_celsius'] = int(raw_value.split()[0])
                    except:
                        pass
                elif attr_name == 'Power_On_Hours':
                    try:
                        attributes['power_on_hours'] = int(raw_value)
                    except:
                        pass
                elif 'Wear' in attr_name or 'Endurance' in attr_name:
                    try:
                        attributes['wear_leveling_count'] = int(parts[5])  # Normalized value
                    except:
                        pass

    return attributes

def collect_ssd_metrics():
    """Collect SSD-specific metrics including SMART data"""
    hostname = get_hostname()
    timestamp = datetime.now()
    metrics = []

    ssd_devices = get_ssd_devices()
    logger.info(f"Found SSD devices: {ssd_devices}")

    for device in ssd_devices:
        smart_data = get_smart_data(device)
        attributes = parse_smart_attributes(smart_data)

        device_name = device.split('/')[-1]

        # Basic device info metric
        metrics.append({
            'metric_name': 'ssd.device.info',
            'value': 1,
            'timestamp': timestamp.isoformat(),
            'resource_attributes': {'hostname': hostname},
            'attributes': {'device_name': device_name, 'device_path': device}
        })

        # SMART attributes
        if attributes.get('temperature_celsius'):
            metrics.append({
                'metric_name': 'ssd.smart.temperature_celsius_raw',
                'value': attributes['temperature_celsius'],
                'timestamp': timestamp.isoformat(),
                'resource_attributes': {'hostname': hostname},
                'attributes': {'device_name': device_name}
            })

        if attributes.get('power_on_hours'):
            metrics.append({
                'metric_name': 'ssd.smart.power_on_hours_raw',
                'value': attributes['power_on_hours'],
                'timestamp': timestamp.isoformat(),
                'resource_attributes': {'hostname': hostname},
                'attributes': {'device_name': device_name}
            })

        if attributes.get('wear_leveling_count'):
            metrics.append({
                'metric_name': 'ssd.smart.wear_leveling_count',
                'value': attributes['wear_leveling_count'],
                'timestamp': timestamp.isoformat(),
                'resource_attributes': {'hostname': hostname},
                'attributes': {'device_name': device_name}
            })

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
    logger.info(f"Starting remote metrics collector on {hostname}")

    while True:
        try:
            all_metrics = []

            # Collect system metrics
            system_metrics = collect_system_metrics()
            all_metrics.extend(system_metrics)
            logger.info(f"Collected {len(system_metrics)} system metrics from {hostname}")

            # Collect SSD metrics
            ssd_metrics = collect_ssd_metrics()
            all_metrics.extend(ssd_metrics)
            logger.info(f"Collected {len(ssd_metrics)} SSD metrics from {len(get_ssd_devices())} devices on {hostname}")

            # Send metrics
            if all_metrics:
                send_metrics_to_dashboard(all_metrics)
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