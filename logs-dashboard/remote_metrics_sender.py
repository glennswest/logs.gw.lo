#!/usr/bin/env python3
"""
Remote Metrics Sender for Physical Hosts
Collects system and SSD metrics from physical hosts and sends to logs.gw.lo
"""

import os
import time
import json
import psutil
import subprocess
import logging
import requests
import socket
from datetime import datetime

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuration
LOGS_SERVER = 'http://logs.gw.lo:8080'
METRICS_ENDPOINT = f'{LOGS_SERVER}/api/metrics/ingest'

def get_hostname():
    """Get system hostname"""
    return socket.gethostname()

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

def collect_system_metrics():
    """Collect system performance metrics"""
    hostname = get_hostname()
    timestamp = datetime.now()

    metrics = []

    try:
        # CPU metrics
        cpu_percent = psutil.cpu_percent(interval=1)
        cpu_count = psutil.cpu_count()

        metrics.append({
            'metric_name': 'system.cpu.utilization',
            'timestamp': timestamp.isoformat(),
            'value': cpu_percent,
            'unit': 'percent',
            'attributes': {'type': 'total'},
            'resource_attributes': {'hostname': hostname, 'service.name': 'system-monitor'},
            'scope_name': 'remote-collector',
            'scope_version': '1.0'
        })

        # Memory metrics
        memory = psutil.virtual_memory()
        metrics.append({
            'metric_name': 'system.memory.utilization',
            'timestamp': timestamp.isoformat(),
            'value': memory.percent,
            'unit': 'percent',
            'attributes': {'type': 'used'},
            'resource_attributes': {'hostname': hostname, 'service.name': 'system-monitor'},
            'scope_name': 'remote-collector',
            'scope_version': '1.0'
        })

        # Disk metrics
        disk_usage = psutil.disk_usage('/')
        disk_percent = (disk_usage.used / disk_usage.total) * 100

        metrics.append({
            'metric_name': 'system.filesystem.utilization',
            'timestamp': timestamp.isoformat(),
            'value': disk_percent,
            'unit': 'percent',
            'attributes': {'device': '/', 'type': 'used'},
            'resource_attributes': {'hostname': hostname, 'service.name': 'system-monitor'},
            'scope_name': 'remote-collector',
            'scope_version': '1.0'
        })

        # Network metrics
        network_io = psutil.net_io_counters()
        metrics.append({
            'metric_name': 'system.network.io',
            'timestamp': timestamp.isoformat(),
            'value': network_io.bytes_sent,
            'unit': 'bytes',
            'attributes': {'direction': 'transmit'},
            'resource_attributes': {'hostname': hostname, 'service.name': 'system-monitor'},
            'scope_name': 'remote-collector',
            'scope_version': '1.0'
        })

        metrics.append({
            'metric_name': 'system.network.io',
            'timestamp': timestamp.isoformat(),
            'value': network_io.bytes_recv,
            'unit': 'bytes',
            'attributes': {'direction': 'receive'},
            'resource_attributes': {'hostname': hostname, 'service.name': 'system-monitor'},
            'scope_name': 'remote-collector',
            'scope_version': '1.0'
        })

    except Exception as e:
        logger.error(f"Error collecting system metrics: {e}")

    return metrics

def collect_ssd_metrics():
    """Collect SSD health and performance metrics"""
    hostname = get_hostname()
    timestamp = datetime.now()

    metrics = []
    ssd_devices = get_ssd_devices()

    for device in ssd_devices:
        try:
            # Get SMART data including health status and device info
            result = subprocess.run(['smartctl', '-A', '-H', '-i', '-j', device],
                                  capture_output=True, text=True)

            if result.returncode == 0:
                smart_data = json.loads(result.stdout)

                device_name = device.split('/')[-1]
                model_name = smart_data.get('model_name', 'Unknown')

                # Temperature - handle NVMe and ATA drives
                temperature = None

                # Check for NVMe temperature first
                if 'nvme_smart_health_information_log' in smart_data:
                    nvme_log = smart_data['nvme_smart_health_information_log']
                    if 'temperature' in nvme_log:
                        temperature = nvme_log['temperature']
                # Check for direct temperature field (ATA drives with newer smartctl)
                elif 'temperature' in smart_data:
                    if isinstance(smart_data['temperature'], dict) and 'current' in smart_data['temperature']:
                        temperature = smart_data['temperature']['current']
                    elif isinstance(smart_data['temperature'], (int, float)):
                        temperature = smart_data['temperature']
                # Fallback to SMART attributes for older ATA drives
                elif 'ata_smart_attributes' in smart_data:
                    temp_attrs = [190, 194]  # Common temperature attribute IDs
                    for attr_id in temp_attrs:
                        for attr in smart_data['ata_smart_attributes']['table']:
                            if attr['id'] == attr_id:
                                temperature = attr['raw']['value']
                                break
                        if temperature:
                            break

                if temperature:
                    metrics.append({
                        'metric_name': 'ssd.temperature',
                        'timestamp': timestamp.isoformat(),
                        'value': float(temperature),
                        'unit': 'celsius',
                        'attributes': {'device': device_name, 'model': model_name},
                        'resource_attributes': {'hostname': hostname, 'service.name': 'ssd-monitor'},
                        'scope_name': 'remote-ssd-collector',
                        'scope_version': '1.0'
                    })

                # Power on hours - handle NVMe and ATA drives
                power_on_hours = None

                # Check for NVMe power on hours first
                if 'nvme_smart_health_information_log' in smart_data:
                    nvme_log = smart_data['nvme_smart_health_information_log']
                    if 'power_on_hours' in nvme_log:
                        power_on_hours = nvme_log['power_on_hours']
                # Check for direct power_on_time field
                elif 'power_on_time' in smart_data and 'hours' in smart_data['power_on_time']:
                    power_on_hours = smart_data['power_on_time']['hours']
                # Fallback to SMART attributes for ATA drives
                elif 'ata_smart_attributes' in smart_data:
                    for attr in smart_data['ata_smart_attributes']['table']:
                        if attr['id'] == 9:  # Power on hours
                            power_on_hours = attr['raw']['value']
                            break

                if power_on_hours:
                    metrics.append({
                        'metric_name': 'ssd.power_on_hours',
                        'timestamp': timestamp.isoformat(),
                        'value': float(power_on_hours),
                        'unit': 'hours',
                        'attributes': {'device': device_name, 'model': model_name},
                        'resource_attributes': {'hostname': hostname, 'service.name': 'ssd-monitor'},
                        'scope_name': 'remote-ssd-collector',
                        'scope_version': '1.0'
                    })

                # Wear leveling count
                wear_leveling = None

                # Check for NVMe wear percentage first
                if 'nvme_smart_health_information_log' in smart_data:
                    nvme_log = smart_data['nvme_smart_health_information_log']
                    if 'percentage_used' in nvme_log:
                        wear_leveling = nvme_log['percentage_used']

                # Fall back to ATA SMART attributes if no NVMe data
                elif 'ata_smart_attributes' in smart_data:
                    for attr in smart_data['ata_smart_attributes']['table']:
                        if attr['id'] in [177, 233, 202]:  # Common wear leveling attributes
                            # Use normalized value for wear percentage
                            wear_leveling = 100 - attr['value']  # Convert to wear percentage
                            break

                if wear_leveling is not None:
                    metrics.append({
                        'metric_name': 'ssd.wear_leveling',
                        'timestamp': timestamp.isoformat(),
                        'value': float(wear_leveling),
                        'unit': 'percent',
                        'attributes': {'device': device_name, 'model': model_name},
                        'resource_attributes': {'hostname': hostname, 'service.name': 'ssd-monitor'},
                        'scope_name': 'remote-ssd-collector',
                        'scope_version': '1.0'
                    })

                # Health status
                health_status = smart_data.get('smart_status', {}).get('passed', False)
                metrics.append({
                    'metric_name': 'ssd.health_status',
                    'timestamp': timestamp.isoformat(),
                    'value': 1.0 if health_status else 0.0,
                    'unit': 'boolean',
                    'attributes': {'device': device_name, 'model': model_name, 'status': 'PASSED' if health_status else 'FAILED'},
                    'resource_attributes': {'hostname': hostname, 'service.name': 'ssd-monitor'},
                    'scope_name': 'remote-ssd-collector',
                    'scope_version': '1.0'
                })

                # Additional NVMe metrics
                if 'nvme_smart_health_information_log' in smart_data:
                    nvme_log = smart_data['nvme_smart_health_information_log']

                    # Available spare percentage
                    if 'available_spare' in nvme_log:
                        metrics.append({
                            'metric_name': 'ssd.available_spare',
                            'timestamp': timestamp.isoformat(),
                            'value': float(nvme_log['available_spare']),
                            'unit': 'percent',
                            'attributes': {'device': device_name, 'model': model_name},
                            'resource_attributes': {'hostname': hostname, 'service.name': 'ssd-monitor'},
                            'scope_name': 'remote-ssd-collector',
                            'scope_version': '1.0'
                        })

                    # Available spare threshold
                    if 'available_spare_threshold' in nvme_log:
                        metrics.append({
                            'metric_name': 'ssd.available_spare_threshold',
                            'timestamp': timestamp.isoformat(),
                            'value': float(nvme_log['available_spare_threshold']),
                            'unit': 'percent',
                            'attributes': {'device': device_name, 'model': model_name},
                            'resource_attributes': {'hostname': hostname, 'service.name': 'ssd-monitor'},
                            'scope_name': 'remote-ssd-collector',
                            'scope_version': '1.0'
                        })

                    # Data units read and written
                    if 'data_units_read' in nvme_log:
                        metrics.append({
                            'metric_name': 'ssd.data_units_read',
                            'timestamp': timestamp.isoformat(),
                            'value': float(nvme_log['data_units_read']),
                            'unit': 'count',
                            'attributes': {'device': device_name, 'model': model_name},
                            'resource_attributes': {'hostname': hostname, 'service.name': 'ssd-monitor'},
                            'scope_name': 'remote-ssd-collector',
                            'scope_version': '1.0'
                        })

                    if 'data_units_written' in nvme_log:
                        metrics.append({
                            'metric_name': 'ssd.data_units_written',
                            'timestamp': timestamp.isoformat(),
                            'value': float(nvme_log['data_units_written']),
                            'unit': 'count',
                            'attributes': {'device': device_name, 'model': model_name},
                            'resource_attributes': {'hostname': hostname, 'service.name': 'ssd-monitor'},
                            'scope_name': 'remote-ssd-collector',
                            'scope_version': '1.0'
                        })

                    # Host read and write commands
                    if 'host_reads' in nvme_log:
                        metrics.append({
                            'metric_name': 'ssd.host_reads',
                            'timestamp': timestamp.isoformat(),
                            'value': float(nvme_log['host_reads']),
                            'unit': 'count',
                            'attributes': {'device': device_name, 'model': model_name},
                            'resource_attributes': {'hostname': hostname, 'service.name': 'ssd-monitor'},
                            'scope_name': 'remote-ssd-collector',
                            'scope_version': '1.0'
                        })

                    if 'host_writes' in nvme_log:
                        metrics.append({
                            'metric_name': 'ssd.host_writes',
                            'timestamp': timestamp.isoformat(),
                            'value': float(nvme_log['host_writes']),
                            'unit': 'count',
                            'attributes': {'device': device_name, 'model': model_name},
                            'resource_attributes': {'hostname': hostname, 'service.name': 'ssd-monitor'},
                            'scope_name': 'remote-ssd-collector',
                            'scope_version': '1.0'
                        })

                    # Power cycles
                    if 'power_cycles' in nvme_log:
                        metrics.append({
                            'metric_name': 'ssd.power_cycles',
                            'timestamp': timestamp.isoformat(),
                            'value': float(nvme_log['power_cycles']),
                            'unit': 'count',
                            'attributes': {'device': device_name, 'model': model_name},
                            'resource_attributes': {'hostname': hostname, 'service.name': 'ssd-monitor'},
                            'scope_name': 'remote-ssd-collector',
                            'scope_version': '1.0'
                        })

                    # Unsafe shutdowns
                    if 'unsafe_shutdowns' in nvme_log:
                        metrics.append({
                            'metric_name': 'ssd.unsafe_shutdowns',
                            'timestamp': timestamp.isoformat(),
                            'value': float(nvme_log['unsafe_shutdowns']),
                            'unit': 'count',
                            'attributes': {'device': device_name, 'model': model_name},
                            'resource_attributes': {'hostname': hostname, 'service.name': 'ssd-monitor'},
                            'scope_name': 'remote-ssd-collector',
                            'scope_version': '1.0'
                        })

                    # Media errors
                    if 'media_errors' in nvme_log:
                        metrics.append({
                            'metric_name': 'ssd.media_errors',
                            'timestamp': timestamp.isoformat(),
                            'value': float(nvme_log['media_errors']),
                            'unit': 'count',
                            'attributes': {'device': device_name, 'model': model_name},
                            'resource_attributes': {'hostname': hostname, 'service.name': 'ssd-monitor'},
                            'scope_name': 'remote-ssd-collector',
                            'scope_version': '1.0'
                        })

                # Serial number and firmware version (from device info)
                if 'serial_number' in smart_data:
                    metrics.append({
                        'metric_name': 'ssd.info',
                        'timestamp': timestamp.isoformat(),
                        'value': 1.0,
                        'unit': 'info',
                        'attributes': {
                            'device': device_name,
                            'model': model_name,
                            'serial_number': smart_data['serial_number'],
                            'firmware_version': smart_data.get('firmware_version', 'Unknown')
                        },
                        'resource_attributes': {'hostname': hostname, 'service.name': 'ssd-monitor'},
                        'scope_name': 'remote-ssd-collector',
                        'scope_version': '1.0'
                    })

        except Exception as e:
            logger.error(f"Error collecting SSD metrics for {device}: {e}")

    return metrics

def send_metrics_to_server(metrics):
    """Send metrics to logs.gw.lo server"""
    if not metrics:
        logger.info("No metrics to send")
        return True

    try:
        payload = {'metrics': metrics}
        response = requests.post(
            METRICS_ENDPOINT,
            json=payload,
            timeout=30,
            headers={'Content-Type': 'application/json'}
        )

        if response.status_code == 200:
            logger.info(f"Successfully sent {len(metrics)} metrics to server")
            return True
        else:
            logger.error(f"Server returned status {response.status_code}: {response.text}")
            return False

    except requests.exceptions.RequestException as e:
        logger.error(f"Failed to send metrics to server: {e}")
        return False
    except Exception as e:
        logger.error(f"Unexpected error sending metrics: {e}")
        return False

def main():
    """Main collection and sending function"""
    logger.info(f"Starting metrics collection on {get_hostname()}...")

    # Collect all metrics
    all_metrics = []

    # System metrics
    system_metrics = collect_system_metrics()
    all_metrics.extend(system_metrics)
    logger.info(f"Collected {len(system_metrics)} system metrics")

    # SSD metrics (only if smartctl is available)
    if os.path.exists('/usr/sbin/smartctl'):
        ssd_metrics = collect_ssd_metrics()
        all_metrics.extend(ssd_metrics)
        logger.info(f"Collected {len(ssd_metrics)} SSD metrics")
    else:
        logger.warning("smartctl not found, skipping SSD metrics")

    # Send to server
    if all_metrics:
        success = send_metrics_to_server(all_metrics)
        if success:
            logger.info(f"Successfully sent {len(all_metrics)} metrics to logs.gw.lo")
        else:
            logger.error("Failed to send metrics to server")
    else:
        logger.warning("No metrics collected")

if __name__ == '__main__':
    main()