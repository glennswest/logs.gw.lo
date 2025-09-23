#!/usr/bin/env python3
"""
Real Logs Ingester for ClickHouse
Fetches actual journalctl logs from remote hosts and stores them in ClickHouse
"""

import subprocess
import clickhouse_connect
import json
from datetime import datetime, timedelta
import logging
import time
import re

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuration
CLICKHOUSE_HOST = 'localhost'
CLICKHOUSE_PORT = 8123
CLICKHOUSE_USER = 'default'
CLICKHOUSE_PASSWORD = 'clickhouse'
CLICKHOUSE_DATABASE = 'logs_db'

HOSTS = [
    {'hostname': 'logs.gw.lo', 'user': None},  # Local host, no SSH needed
    {'hostname': 'pve.gw.lo', 'user': 'root'},
    {'hostname': 'pvex.gw.lo', 'user': 'root'}
]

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

def parse_journalctl_line(line):
    """Parse a journalctl JSON line"""
    try:
        entry = json.loads(line)

        # Convert timestamp from microseconds to datetime
        timestamp_us = int(entry.get('__REALTIME_TIMESTAMP', 0))
        timestamp = datetime.fromtimestamp(timestamp_us / 1000000)

        # Extract log level from priority
        priority = int(entry.get('PRIORITY', 6))
        level_map = {0: 'EMERG', 1: 'ALERT', 2: 'CRIT', 3: 'ERR', 4: 'WARNING', 5: 'NOTICE', 6: 'INFO', 7: 'DEBUG'}
        level = level_map.get(priority, 'INFO')

        # Get message
        message = entry.get('MESSAGE', '')

        # Get service/unit info
        unit = entry.get('_SYSTEMD_UNIT', entry.get('SYSLOG_IDENTIFIER', 'unknown'))
        service_name = unit.replace('.service', '')

        # Get hostname
        hostname = entry.get('_HOSTNAME', 'unknown')

        # Get process info
        pid = entry.get('_PID', '')
        comm = entry.get('_COMM', '')

        # Create tags
        tags = []
        if entry.get('_TRANSPORT'):
            tags.append(f"transport:{entry['_TRANSPORT']}")
        if entry.get('SYSLOG_FACILITY'):
            tags.append(f"facility:{entry['SYSLOG_FACILITY']}")

        tag = ','.join(tags) if tags else 'journalctl'

        return {
            'timestamp': timestamp,
            'hostname': hostname,
            'source_host': hostname,
            'environment': 'production',
            'service_name': service_name,
            'tag': tag,
            'message': message[:1000],  # Truncate very long messages
            'level': level,
            'facility': entry.get('SYSLOG_FACILITY', ''),
            'raw_data': line[:2000]  # Keep some raw data for debugging
        }
    except Exception as e:
        logger.warning(f"Failed to parse log line: {e}")
        return None

def fetch_recent_logs(host, minutes=5):
    """Fetch recent logs from a remote host using journalctl"""
    try:
        # Get logs from the last N minutes in JSON format
        if host['user'] is None:
            # Local host
            cmd = [
                'journalctl', '--since', f'{minutes} minutes ago', '--output=json', '--no-pager'
            ]
        else:
            # Remote host
            cmd = [
                'ssh', f"{host['user']}@{host['hostname']}",
                f"journalctl --since '{minutes} minutes ago' --output=json --no-pager"
            ]

        logger.info(f"Fetching logs from {host['hostname']} for last {minutes} minutes...")
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)

        if result.returncode != 0:
            logger.error(f"Failed to fetch logs from {host['hostname']}: {result.stderr}")
            return []

        logs = []
        for line in result.stdout.strip().split('\n'):
            if line.strip():
                parsed = parse_journalctl_line(line)
                if parsed:
                    logs.append(parsed)

        logger.info(f"Fetched {len(logs)} logs from {host['hostname']}")
        return logs

    except Exception as e:
        logger.error(f"Error fetching logs from {host['hostname']}: {e}")
        return []

def insert_logs_to_clickhouse(client, logs):
    """Insert logs into ClickHouse host_logs table"""
    if not logs:
        return

    try:
        # Insert into host_logs table
        client.insert('host_logs', logs)
        logger.info(f"Inserted {len(logs)} logs into ClickHouse")

        # Also create corresponding OpenTelemetry logs for integration
        otel_logs = []
        for log in logs:
            otel_logs.append({
                'timestamp': log['timestamp'],
                'trace_id': f"host-{log['hostname']}-{int(time.time())}",
                'span_id': f"span-{hash(log['message']) % 10000000}",
                'severity_text': log['level'],
                'severity_number': {'DEBUG': 5, 'INFO': 9, 'NOTICE': 10, 'WARNING': 13, 'ERR': 17, 'CRIT': 21, 'ALERT': 22, 'EMERG': 23}.get(log['level'], 9),
                'body': log['message'],
                'attributes': {'source': 'journalctl', 'tag': log['tag'], 'facility': log.get('facility', '')},
                'resource_attributes': {'service.name': log['service_name'], 'hostname': log['hostname'], 'environment': log['environment']},
                'scope_name': 'journalctl-ingester',
                'scope_version': '1.0'
            })

        if otel_logs:
            client.insert('otel_logs', otel_logs)
            logger.info(f"Inserted {len(otel_logs)} OpenTelemetry logs into ClickHouse")

    except Exception as e:
        logger.error(f"Failed to insert logs into ClickHouse: {e}")

def main():
    """Main ingestion loop"""
    logger.info("Starting real logs ingester...")

    client = get_clickhouse_client()
    if not client:
        logger.error("Cannot connect to ClickHouse, exiting")
        return

    while True:
        try:
            all_logs = []

            # Fetch logs from all hosts
            for host in HOSTS:
                logs = fetch_recent_logs(host, minutes=2)  # Get last 2 minutes to avoid duplicates
                all_logs.extend(logs)

            # Insert all logs
            if all_logs:
                insert_logs_to_clickhouse(client, all_logs)
            else:
                logger.info("No new logs to insert")

            # Wait before next fetch
            time.sleep(60)  # Run every minute

        except KeyboardInterrupt:
            logger.info("Stopping ingester...")
            break
        except Exception as e:
            logger.error(f"Error in main loop: {e}")
            time.sleep(10)  # Wait a bit before retrying

if __name__ == '__main__':
    main()