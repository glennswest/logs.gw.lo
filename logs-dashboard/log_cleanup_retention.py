#!/usr/bin/env python3
"""
Log Cleanup and Database Retention Manager
Manages log file cleanup after ingestion and database retention policies
"""

import os
import glob
import time
import logging
import datetime
import clickhouse_connect
from pathlib import Path

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuration
CLICKHOUSE_HOST = 'localhost'
CLICKHOUSE_PORT = 8123
CLICKHOUSE_USER = 'default'
CLICKHOUSE_PASSWORD = 'clickhouse'
CLICKHOUSE_DATABASE = 'logs_db'

# Log file paths
REMOTE_LOG_PATH = '/var/log/remote'

# Retention configuration
WEEKDAY_RETENTION_HOURS = 48  # 2 days for workweek (Mon-Fri)
WEEKEND_RETENTION_HOURS = 96  # 4 days for weekend (Sat-Sun)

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

def get_retention_hours():
    """Get retention hours based on current day"""
    current_day = datetime.datetime.now().weekday()  # 0=Monday, 6=Sunday

    if current_day in [5, 6]:  # Saturday=5, Sunday=6
        return WEEKEND_RETENTION_HOURS
    else:
        return WEEKDAY_RETENTION_HOURS

def cleanup_old_log_files():
    """Clean up log files older than a certain threshold"""
    logger.info("Starting log file cleanup...")

    if not os.path.exists(REMOTE_LOG_PATH):
        logger.warning(f"Remote log path {REMOTE_LOG_PATH} does not exist")
        return

    files_cleaned = 0
    bytes_freed = 0

    # Clean files older than 1 hour to ensure they're fully ingested
    cleanup_threshold = time.time() - 3600  # 1 hour ago

    for host_dir in os.listdir(REMOTE_LOG_PATH):
        host_path = os.path.join(REMOTE_LOG_PATH, host_dir)
        if not os.path.isdir(host_path):
            continue

        # Find log files
        log_files = glob.glob(os.path.join(host_path, '*.log'))

        for log_file in log_files:
            try:
                file_stat = os.stat(log_file)
                file_size = file_stat.st_size

                # Skip if file is too new or empty
                if file_stat.st_mtime > cleanup_threshold:
                    continue

                # Only clean files that haven't been modified recently
                # and are larger than 100 bytes (to avoid cleaning empty/partial files)
                if file_size > 100:
                    # Truncate file instead of deleting to avoid breaking rsyslog
                    with open(log_file, 'w') as f:
                        f.truncate(0)

                    files_cleaned += 1
                    bytes_freed += file_size
                    logger.info(f"Truncated {log_file} (freed {file_size} bytes)")

            except Exception as e:
                logger.error(f"Error processing {log_file}: {e}")

    if files_cleaned > 0:
        logger.info(f"Cleanup completed: {files_cleaned} files truncated, {bytes_freed/1024/1024:.2f} MB freed")
    else:
        logger.info("No files needed cleanup")

def cleanup_database_records():
    """Clean up old database records based on retention policy"""
    client = get_clickhouse_client()
    if not client:
        logger.error("Cannot connect to ClickHouse for cleanup")
        return

    retention_hours = get_retention_hours()
    logger.info(f"Starting database cleanup with {retention_hours}h retention policy")

    try:
        # Calculate cutoff timestamp
        cutoff_time = datetime.datetime.now() - datetime.timedelta(hours=retention_hours)
        cutoff_timestamp = cutoff_time.strftime('%Y-%m-%d %H:%M:%S')

        # Count records to be deleted
        count_queries = [
            ("host_logs", f"SELECT COUNT(*) FROM host_logs WHERE timestamp < '{cutoff_timestamp}'"),
            ("otel_logs", f"SELECT COUNT(*) FROM otel_logs WHERE timestamp < '{cutoff_timestamp}'"),
            ("otel_traces", f"SELECT COUNT(*) FROM otel_traces WHERE finish_time < '{cutoff_timestamp}'"),
            ("otel_metrics", f"SELECT COUNT(*) FROM otel_metrics WHERE timestamp < '{cutoff_timestamp}'")
        ]

        total_to_delete = 0
        for table, query in count_queries:
            try:
                result = client.query(query)
                count = result.result_rows[0][0] if result.result_rows else 0
                total_to_delete += count
                if count > 0:
                    logger.info(f"Will delete {count:,} old records from {table}")
            except Exception as e:
                logger.error(f"Error counting records in {table}: {e}")

        if total_to_delete == 0:
            logger.info("No old records found to delete")
            return

        # Delete old records
        delete_queries = [
            f"ALTER TABLE host_logs DELETE WHERE timestamp < '{cutoff_timestamp}'",
            f"ALTER TABLE otel_logs DELETE WHERE timestamp < '{cutoff_timestamp}'",
            f"ALTER TABLE otel_traces DELETE WHERE finish_time < '{cutoff_timestamp}'",
            f"ALTER TABLE otel_metrics DELETE WHERE timestamp < '{cutoff_timestamp}'"
        ]

        for query in delete_queries:
            try:
                client.command(query)
                logger.info(f"Executed deletion: {query.split()[2]}")
            except Exception as e:
                logger.error(f"Error executing deletion query: {e}")

        logger.info(f"Database cleanup completed. Scheduled deletion of {total_to_delete:,} old records (retention: {retention_hours}h)")
        logger.info("Note: ClickHouse performs deletions asynchronously")

    except Exception as e:
        logger.error(f"Error during database cleanup: {e}")
    finally:
        client.close()

def get_system_stats():
    """Get system statistics for monitoring"""
    try:
        # Disk usage
        stat = os.statvfs(REMOTE_LOG_PATH)
        free_bytes = stat.f_bavail * stat.f_frsize
        total_bytes = stat.f_blocks * stat.f_frsize
        used_bytes = total_bytes - free_bytes

        logger.info(f"Disk usage: {used_bytes/1024/1024/1024:.2f}GB used, {free_bytes/1024/1024/1024:.2f}GB free")

        # Count log files
        total_files = 0
        total_size = 0

        if os.path.exists(REMOTE_LOG_PATH):
            for host_dir in os.listdir(REMOTE_LOG_PATH):
                host_path = os.path.join(REMOTE_LOG_PATH, host_dir)
                if os.path.isdir(host_path):
                    log_files = glob.glob(os.path.join(host_path, '*.log'))
                    total_files += len(log_files)
                    for log_file in log_files:
                        try:
                            total_size += os.path.getsize(log_file)
                        except OSError:
                            pass

        logger.info(f"Log files: {total_files} files, {total_size/1024/1024:.2f}MB total size")

    except Exception as e:
        logger.error(f"Error getting system stats: {e}")

def main():
    """Main cleanup function"""
    logger.info("=" * 50)
    logger.info("Starting log cleanup and retention process")
    logger.info(f"Time: {datetime.datetime.now()}")

    # Get initial stats
    get_system_stats()

    # Perform cleanup operations
    cleanup_old_log_files()
    cleanup_database_records()

    # Get final stats
    logger.info("Final system state:")
    get_system_stats()

    logger.info("Cleanup process completed")
    logger.info("=" * 50)

if __name__ == '__main__':
    main()