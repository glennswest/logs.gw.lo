#!/usr/bin/env python3
"""
Real-time Syslog to ClickHouse Ingester
Monitors syslog files and ingests new entries into ClickHouse in real-time
"""

import time
import os
import re
import clickhouse_connect
from datetime import datetime
import logging
import threading
from pathlib import Path
import select

logging.basicConfig(level=logging.WARNING)
logger = logging.getLogger(__name__)

# Suppress verbose logging from dependencies
logging.getLogger('urllib3').setLevel(logging.WARNING)
logging.getLogger('clickhouse_connect').setLevel(logging.WARNING)

# Configuration
CLICKHOUSE_HOST = 'localhost'
CLICKHOUSE_PORT = 8123
CLICKHOUSE_USER = 'default'
CLICKHOUSE_PASSWORD = 'clickhouse'
CLICKHOUSE_DATABASE = 'logs_db'

# Syslog files to monitor
SYSLOG_FILES = [
    '/var/log/remote/pve/syslog.log',        # Logs are coming in as "pve" hostname
    '/var/log/remote/pvex/syslog.log',       # pvex.gw.lo logs
    '/var/log/remote/upperdecks/syslog.log',  # Keep for legacy logs
    # Note: Removed /var/log/syslog to prevent feedback loop with ingester's own logs
]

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

def parse_syslog_line(line, source_file):
    """Parse a syslog line and convert to ClickHouse format"""
    try:
        # RFC3164 syslog format: <timestamp> <hostname> <tag>: <message>
        # Example: 2025-09-23T10:40:31+00:00 upperdecks fluent-bit[142850]: message

        line = line.strip()
        if not line:
            return None

        # Extract timestamp (ISO format or standard syslog format)
        iso_timestamp_match = re.match(r'^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?[+-]\d{2}:\d{2})\s+(.+)', line)
        std_timestamp_match = re.match(r'^([A-Za-z]{3}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2})\s+(.+)', line)

        if iso_timestamp_match:
            timestamp_str, rest = iso_timestamp_match.groups()
            timestamp = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
        elif std_timestamp_match:
            timestamp_str, rest = std_timestamp_match.groups()
            # Parse standard syslog timestamp (e.g., "Sep 23 16:24:09")
            current_year = datetime.now().year
            try:
                timestamp = datetime.strptime(f"{current_year} {timestamp_str}", "%Y %b %d %H:%M:%S")
            except:
                timestamp = datetime.now()
        else:
            # Fallback to current timestamp
            timestamp = datetime.now()
            rest = line

        # Parse hostname and message
        parts = rest.split(' ', 2)
        if len(parts) >= 3:
            hostname = parts[0]
            tag_and_message = ' '.join(parts[1:])

            # Extract tag (program name)
            tag_match = re.match(r'^([^\[:\s]+)(?:\[(\d+)\])?[:\s]*(.*)$', tag_and_message)
            if tag_match:
                service_name = tag_match.group(1)
                pid = tag_match.group(2)
                message = tag_match.group(3).strip()
            else:
                service_name = 'unknown'
                message = tag_and_message
        else:
            hostname = 'unknown'
            service_name = 'unknown'
            message = rest

        # Determine log level from message content
        level = 'INFO'
        message_lower = message.lower()
        if any(word in message_lower for word in ['error', 'err', 'fail']):
            level = 'ERROR'
        elif any(word in message_lower for word in ['warn', 'warning']):
            level = 'WARNING'
        elif 'debug' in message_lower:
            level = 'DEBUG'

        return {
            'timestamp': timestamp,
            'hostname': hostname,
            'source_host': hostname,
            'environment': 'production',
            'service_name': service_name,
            'tag': f'syslog-{Path(source_file).stem}',
            'message': message[:1000],  # Truncate very long messages
            'level': level,
            'facility': 'syslog',
            'raw_data': line[:500]  # Keep some raw data for debugging
        }
    except Exception as e:
        logger.warning(f"Failed to parse syslog line: {e} - Line: {line[:100]}")
        return None

def insert_logs_to_clickhouse(client, logs):
    """Insert logs into ClickHouse"""
    if not logs:
        return

    # Create a new client instance for this thread to avoid concurrency issues
    thread_client = get_clickhouse_client()
    if not thread_client:
        logger.error("Failed to create ClickHouse client for thread")
        return

    try:
        # Convert logs to column format for host_logs table
        host_logs_data = []
        for log in logs:
            host_logs_data.append([
                log['timestamp'],
                log['hostname'],
                log['source_host'],
                log['environment'],
                log['service_name'],
                log['tag'],
                log['message'],
                log['level'],
                log['facility'],
                log['raw_data']
            ])

        # Insert into host_logs table
        thread_client.insert('host_logs', host_logs_data,
                           column_names=['timestamp', 'hostname', 'source_host', 'environment',
                                       'service_name', 'tag', 'message', 'level', 'facility', 'raw_data'])

        # Also create corresponding OpenTelemetry logs for dashboard integration
        otel_logs_data = []
        for log in logs:
            otel_logs_data.append([
                log['timestamp'],
                f"syslog-{log['hostname']}-{int(time.time())}",
                f"span-{hash(log['message']) % 10000000}",
                log['level'],
                {'DEBUG': 5, 'INFO': 9, 'WARNING': 13, 'ERROR': 17}.get(log['level'], 9),
                log['message'],
                {'source': 'syslog-realtime', 'tag': log['tag'], 'facility': log.get('facility', '')},
                {'service.name': log['service_name'], 'hostname': log['hostname'], 'environment': log['environment']},
                'syslog-ingester',
                '1.0'
            ])

        if otel_logs_data:
            thread_client.insert('otel_logs', otel_logs_data,
                               column_names=['timestamp', 'trace_id', 'span_id', 'severity_text',
                                           'severity_number', 'body', 'attributes', 'resource_attributes',
                                           'scope_name', 'scope_version'])

    except Exception as e:
        import traceback
        logger.error(f"Failed to insert logs into ClickHouse: {e}")
        logger.error(f"Full traceback: {traceback.format_exc()}")
    finally:
        # Close the thread-specific client
        if thread_client:
            thread_client.close()

def tail_file(file_path, callback):
    """Tail a file and call callback for each new line"""
    try:
        if not os.path.exists(file_path):
            logger.error(f"File does not exist: {file_path}")
            return

        # Removed verbose tailing message

        with open(file_path, 'r') as file:
            # Move to end of file
            file.seek(0, 2)

            while True:
                line = file.readline()
                if line:
                    callback(line.rstrip(), file_path)
                else:
                    time.sleep(0.1)  # Brief pause when no new data

    except Exception as e:
        logger.error(f"Error tailing {file_path}: {e}")

class SyslogIngester:
    def __init__(self):
        self.client = get_clickhouse_client()
        self.log_buffer = []
        self.buffer_lock = threading.Lock()
        self.max_buffer_size = 100
        self.flush_interval = 5  # seconds

    def process_line(self, line, source_file):
        """Process a new syslog line"""
        parsed = parse_syslog_line(line, source_file)
        if parsed:
            with self.buffer_lock:
                self.log_buffer.append(parsed)

                # Flush if buffer is full
                if len(self.log_buffer) >= self.max_buffer_size:
                    self.flush_buffer()

    def flush_buffer(self):
        """Flush buffer to ClickHouse"""
        if not self.log_buffer or not self.client:
            return

        logs_to_insert = self.log_buffer.copy()
        self.log_buffer.clear()

        # Insert directly instead of creating threads to avoid connection leaks
        self.insert_logs_directly(logs_to_insert)

    def insert_logs_directly(self, logs):
        """Insert logs using the main client connection"""
        if not logs or not self.client:
            return

        try:
            # Convert logs to column format for host_logs table
            host_logs_data = []
            for log in logs:
                host_logs_data.append([
                    log['timestamp'],
                    log['hostname'],
                    log['source_host'],
                    log['environment'],
                    log['service_name'],
                    log['tag'],
                    log['message'],
                    log['level'],
                    log['facility'],
                    log['raw_data']
                ])

            # Insert into host_logs table
            self.client.insert('host_logs', host_logs_data,
                               column_names=['timestamp', 'hostname', 'source_host', 'environment',
                                           'service_name', 'tag', 'message', 'level', 'facility', 'raw_data'])

            # Also create corresponding OpenTelemetry logs for dashboard integration
            otel_logs_data = []
            for log in logs:
                otel_logs_data.append([
                    log['timestamp'],
                    f"syslog-{log['hostname']}-{int(time.time())}",
                    f"span-{hash(log['message']) % 10000000}",
                    log['level'],
                    {'DEBUG': 5, 'INFO': 9, 'WARNING': 13, 'ERROR': 17}.get(log['level'], 9),
                    log['message'],
                    {'source': 'syslog-realtime', 'tag': log['tag'], 'facility': log.get('facility', '')},
                    {'service.name': log['service_name'], 'hostname': log['hostname'], 'environment': log['environment']},
                    'syslog-ingester',
                    '1.0'
                ])

            if otel_logs_data:
                self.client.insert('otel_logs', otel_logs_data,
                                   column_names=['timestamp', 'trace_id', 'span_id', 'severity_text',
                                               'severity_number', 'body', 'attributes', 'resource_attributes',
                                               'scope_name', 'scope_version'])

            # Only log errors, not successful inserts to reduce log noise
            pass

        except Exception as e:
            logger.error(f"Failed to insert logs into ClickHouse: {e}")

    def start_periodic_flush(self):
        """Start periodic buffer flush"""
        def flush_periodically():
            while True:
                time.sleep(self.flush_interval)
                with self.buffer_lock:
                    if self.log_buffer:
                        self.flush_buffer()

        threading.Thread(target=flush_periodically, daemon=True).start()

    def start(self):
        """Start the syslog ingester"""
        if not self.client:
            logger.error("Cannot connect to ClickHouse, exiting")
            return

        logger.warning("Starting real-time syslog ingester...")

        # Start periodic flush
        self.start_periodic_flush()

        # Start tailing files
        threads = []
        for file_path in SYSLOG_FILES:
            if os.path.exists(file_path):
                thread = threading.Thread(
                    target=tail_file,
                    args=(file_path, self.process_line),
                    daemon=True
                )
                thread.start()
                threads.append(thread)
                # Only log startup message, not per-file monitoring

        if not threads:
            logger.error("No syslog files found to monitor")
            return

        try:
            # Keep main thread alive
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            logger.info("Stopping syslog ingester...")
            # Final flush
            with self.buffer_lock:
                if self.log_buffer:
                    self.flush_buffer()

def main():
    ingester = SyslogIngester()
    ingester.start()

if __name__ == '__main__':
    main()