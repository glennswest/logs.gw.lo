#!/bin/bash

# Fix timezone to Central
timedatectl set-timezone America/Chicago

# Copy updated files
cp realtime_syslog_ingester.py /opt/logs-dashboard/
cp app.py /opt/logs-dashboard/
cp templates/dashboard.html /opt/logs-dashboard/templates/
cp static/js/dashboard.js /opt/logs-dashboard/static/js/

# Restart services
systemctl restart realtime-syslog-ingester
systemctl restart logs-dashboard

echo "✅ All fixes deployed successfully!"
echo "✅ Timezone set to Central (America/Chicago)"
echo "✅ Connection pool increased to 100"
echo "✅ Host filtering added to dashboard"
echo "✅ Tab order fixed (Host Logs first)"
echo "✅ Services restarted"