#!/usr/bin/env python3
"""
Remove upperdecks entries from ClickHouse database
"""

import clickhouse_connect
import logging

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
            database=CLICKHOUSE_DATABASE
        )
        return client
    except Exception as e:
        logger.error(f"Failed to connect to ClickHouse: {e}")
        return None

def cleanup_upperdecks_logs():
    """Remove upperdecks related log entries"""
    client = get_clickhouse_client()
    if not client:
        logger.error("Cannot connect to ClickHouse")
        return False

    try:
        # Count existing upperdecks entries in host_logs
        count_query = """
        SELECT COUNT(*) FROM host_logs
        WHERE hostname = 'upperdecks' OR source_host = 'upperdecks'
        """
        count_result = client.query(count_query)
        host_logs_count = count_result.result_rows[0][0] if count_result.result_rows else 0
        logger.info(f"Found {host_logs_count} upperdecks entries in host_logs")

        # Count existing upperdecks entries in otel_logs
        otel_count_query = """
        SELECT COUNT(*) FROM otel_logs
        WHERE resource_attributes['hostname'] = 'upperdecks' OR resource_attributes['service.name'] LIKE '%upperdecks%'
        """
        otel_count_result = client.query(otel_count_query)
        otel_logs_count = otel_count_result.result_rows[0][0] if otel_count_result.result_rows else 0
        logger.info(f"Found {otel_logs_count} upperdecks entries in otel_logs")

        if host_logs_count == 0 and otel_logs_count == 0:
            logger.info("No upperdecks entries found to remove")
            return True

        # Remove from host_logs table
        if host_logs_count > 0:
            delete_host_query = """
            ALTER TABLE host_logs DELETE
            WHERE hostname = 'upperdecks' OR source_host = 'upperdecks'
            """
            client.command(delete_host_query)
            logger.info(f"Scheduled deletion of {host_logs_count} upperdecks entries from host_logs")

        # Remove from otel_logs table
        if otel_logs_count > 0:
            delete_otel_query = """
            ALTER TABLE otel_logs DELETE
            WHERE resource_attributes['hostname'] = 'upperdecks' OR resource_attributes['service.name'] LIKE '%upperdecks%'
            """
            client.command(delete_otel_query)
            logger.info(f"Scheduled deletion of {otel_logs_count} upperdecks entries from otel_logs")

        logger.info("Deletion commands executed. Note: ClickHouse performs deletions asynchronously.")
        logger.info("It may take a few minutes for the entries to be fully removed.")

        return True

    except Exception as e:
        logger.error(f"Error during cleanup: {e}")
        return False
    finally:
        client.close()

if __name__ == '__main__':
    success = cleanup_upperdecks_logs()
    if success:
        print("✅ Upperdecks cleanup completed successfully")
    else:
        print("❌ Upperdecks cleanup failed")