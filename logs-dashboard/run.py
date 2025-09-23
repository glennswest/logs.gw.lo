#!/usr/bin/env python3
"""
Production runner for OpenTelemetry ClickHouse Dashboard
"""

from app import app
import os

if __name__ == '__main__':
    # Production settings
    host = os.environ.get('DASHBOARD_HOST', '0.0.0.0')
    port = int(os.environ.get('DASHBOARD_PORT', 8080))
    debug = os.environ.get('FLASK_ENV') == 'development'

    print(f"Starting OpenTelemetry Dashboard on {host}:{port}")
    print(f"Debug mode: {debug}")
    print(f"ClickHouse host: {os.environ.get('CLICKHOUSE_HOST', 'localhost')}")

    app.run(host=host, port=port, debug=debug)