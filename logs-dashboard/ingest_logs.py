#!/usr/bin/env python3
"""
Simple OpenTelemetry to ClickHouse ingestion script
Processes logs from OpenTelemetry Collector and stores them in ClickHouse
"""

import json
import time
import clickhouse_connect
from datetime import datetime
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def get_clickhouse_client():
    """Create ClickHouse client connection"""
    return clickhouse_connect.get_client(
        host='localhost',
        port=8123,
        username='default',
        password='clickhouse',
        database='logs_db'
    )

def ingest_sample_data():
    """Generate sample data to populate the dashboard"""
    client = get_clickhouse_client()

    # Sample log entries from both hosts
    sample_logs = [
        {
            'timestamp': datetime.now(),
            'trace_id': f'trace-{int(time.time())}',
            'span_id': f'span-{int(time.time())}',
            'severity_text': 'INFO',
            'severity_number': 9,
            'body': f'Sample log from pve.gw.lo at {datetime.now()}',
            'attributes': {'source': 'fluent-bit', 'tag': 'pve.syslog'},
            'resource_attributes': {'service.name': 'proxmox-ve', 'hostname': 'pve.gw.lo'},
            'scope_name': 'fluent-bit',
            'scope_version': '1.0'
        },
        {
            'timestamp': datetime.now(),
            'trace_id': f'trace-{int(time.time())+1}',
            'span_id': f'span-{int(time.time())+1}',
            'severity_text': 'WARN',
            'severity_number': 13,
            'body': f'Sample warning from pvex.gw.lo at {datetime.now()}',
            'attributes': {'source': 'fluent-bit', 'tag': 'pvex.systemd'},
            'resource_attributes': {'service.name': 'proxmox-ve-extended', 'hostname': 'pvex.gw.lo'},
            'scope_name': 'fluent-bit',
            'scope_version': '1.0'
        }
    ]

    # Insert sample logs
    for log in sample_logs:
        client.insert('otel_logs', [log])

    # Sample host logs
    host_logs = [
        {
            'timestamp': datetime.now(),
            'hostname': 'pve.gw.lo',
            'source_host': 'pve.gw.lo',
            'environment': 'production',
            'service_name': 'proxmox-ve',
            'tag': 'pve.syslog',
            'message': f'Fluent Bit processed log at {datetime.now()}',
            'level': 'INFO'
        },
        {
            'timestamp': datetime.now(),
            'hostname': 'pvex.gw.lo',
            'source_host': 'pvex.gw.lo',
            'environment': 'production',
            'service_name': 'proxmox-ve-extended',
            'tag': 'pvex.systemd',
            'message': f'SystemD journal entry at {datetime.now()}',
            'level': 'INFO'
        }
    ]

    # Insert host logs
    for log in host_logs:
        client.insert('host_logs', [log])

    logger.info(f"Inserted {len(sample_logs)} OpenTelemetry logs and {len(host_logs)} host logs")

def main():
    """Main ingestion loop"""
    logger.info("Starting OpenTelemetry log ingestion...")

    while True:
        try:
            ingest_sample_data()
            time.sleep(60)  # Insert sample data every minute
        except Exception as e:
            logger.error(f"Error in ingestion: {e}")
            time.sleep(10)

if __name__ == '__main__':
    main()