// OpenTelemetry ClickHouse Dashboard JavaScript
class Dashboard {
    constructor() {
        this.refreshInterval = 30000; // 30 seconds
        this.chart = null;
        this.currentLogHours = 6;
        this.currentHostLogHours = 6;
        this.currentTraceHours = 6;
        this.currentTimeRange = 24;

        this.init();
    }

    init() {
        this.initChart();
        this.bindEvents();
        this.loadHosts();
        this.loadInitialData();
        this.startAutoRefresh();
        this.updateTimestamp();
    }

    initChart() {
        try {
            if (typeof Chart === 'undefined') {
                console.warn('Chart.js not loaded, skipping chart initialization');
                return;
            }
            const ctx = document.getElementById('timelineChart').getContext('2d');
            this.chart = new Chart(ctx, {
            type: 'line',
            data: {
                labels: [],
                datasets: [{
                    label: 'Log Count',
                    data: [],
                    borderColor: '#0d6efd',
                    backgroundColor: 'rgba(13, 110, 253, 0.1)',
                    borderWidth: 2,
                    fill: true,
                    tension: 0.4,
                    pointBackgroundColor: '#0d6efd',
                    pointBorderColor: '#ffffff',
                    pointBorderWidth: 2,
                    pointRadius: 4,
                    pointHoverRadius: 6
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                interaction: {
                    intersect: false,
                    mode: 'index'
                },
                scales: {
                    x: {
                        type: 'time',
                        time: {
                            displayFormats: {
                                hour: 'HH:mm',
                                day: 'MM-DD'
                            }
                        },
                        title: {
                            display: true,
                            text: 'Time'
                        }
                    },
                    y: {
                        beginAtZero: true,
                        title: {
                            display: true,
                            text: 'Log Count'
                        }
                    }
                },
                plugins: {
                    legend: {
                        display: false
                    },
                    tooltip: {
                        backgroundColor: 'rgba(0, 0, 0, 0.8)',
                        titleColor: '#ffffff',
                        bodyColor: '#ffffff',
                        borderColor: '#0d6efd',
                        borderWidth: 1
                    }
                },
                elements: {
                    point: {
                        hoverBackgroundColor: '#0d6efd',
                        hoverBorderColor: '#ffffff',
                        hoverBorderWidth: 3
                    }
                }
            }
        });
        } catch (error) {
            console.error('Error initializing chart:', error);
            // Continue without chart if Chart.js fails
        }
    }

    bindEvents() {
        // Time range buttons for chart
        document.querySelectorAll('input[name="timeRange"]').forEach(radio => {
            radio.addEventListener('change', (e) => {
                this.currentTimeRange = parseInt(e.target.value);
                this.loadTimelineData();
            });
        });

        // Manual refresh button (if added)
        const refreshBtn = document.getElementById('refresh-btn');
        if (refreshBtn) {
            refreshBtn.addEventListener('click', () => this.loadAllData());
        }
    }

    async loadHosts() {
        try {
            const response = await fetch('/api/hosts');
            const hosts = await response.json();

            const hostFilter = document.getElementById('hostFilter');
            if (hostFilter && response.ok) {
                // Clear existing options except "All Hosts"
                hostFilter.innerHTML = '<option value="">All Hosts</option>';

                // Add each host option
                hosts.forEach(host => {
                    const option = document.createElement('option');
                    option.value = host.hostname;
                    option.textContent = host.display_name;
                    hostFilter.appendChild(option);
                });
            }
        } catch (error) {
            console.error('Error loading hosts:', error);
        }
    }

    async loadInitialData() {
        await this.loadAllData();
    }

    async loadAllData() {
        console.log('Loading dashboard data...');
        this.setStatus('connecting', 'Refreshing...');

        try {
            console.log('Starting parallel data load...');
            await Promise.all([
                this.loadStats(),
                this.loadTimelineData(),
                this.loadRecentLogs(),
                this.loadRecentHostLogs(),
                this.loadRecentTraces(),
                this.loadRecentMetrics()
            ]);

            this.setStatus('online', 'Connected');
            this.updateTimestamp();
            console.log('Dashboard data loaded successfully');
        } catch (error) {
            console.error('Error loading data:', error);
            this.setStatus('offline', 'Connection Error: ' + error.message);
        }
    }

    async loadStats() {
        try {
            console.log('Fetching stats...');
            const response = await fetch('/api/stats');
            console.log('Stats response status:', response.status);
            const stats = await response.json();
            console.log('Stats data:', stats);

            if (response.ok) {
                document.getElementById('logs-count').textContent = this.formatNumber(stats.otel_logs_24h || 0);
                document.getElementById('traces-count').textContent = this.formatNumber(stats.otel_traces_24h || 0);
                document.getElementById('metrics-count').textContent = this.formatNumber(stats.otel_metrics_24h || 0);
                document.getElementById('spans-count').textContent = this.formatNumber(stats.internal_spans_24h || 0);
                document.getElementById('host-logs-count').textContent = this.formatNumber(stats.host_logs_24h || 0);

                const total = (stats.otel_logs_24h || 0) + (stats.otel_traces_24h || 0) +
                             (stats.otel_metrics_24h || 0) + (stats.internal_spans_24h || 0) +
                             (stats.host_logs_24h || 0);
                document.getElementById('total-count').textContent = this.formatNumber(total);
            } else {
                console.error('Failed to load stats:', stats);
            }
        } catch (error) {
            console.error('Error loading stats:', error);
        }
    }

    async loadTimelineData() {
        try {
            const response = await fetch(`/api/logs/timeline?hours=${this.currentTimeRange}`);
            const timeline = await response.json();

            if (response.ok && this.chart) {
                const labels = timeline.map(item => item.timestamp);
                const data = timeline.map(item => item.count);

                this.chart.data.labels = labels;
                this.chart.data.datasets[0].data = data;
                this.chart.update();
            }
        } catch (error) {
            console.error('Error loading timeline data:', error);
        }
    }

    async loadRecentLogs() {
        try {
            console.log('Fetching recent logs...');
            const response = await fetch(`/api/logs/recent?hours=${this.currentLogHours}&limit=50`);
            console.log('Logs response status:', response.status);
            const logs = await response.json();
            console.log('Logs data:', logs);

            if (response.ok) {
                this.updateLogsTable(logs);
            } else {
                this.showTableError('logs-table', 'Failed to load logs');
            }
        } catch (error) {
            console.error('Error loading recent logs:', error);
            this.showTableError('logs-table', 'Network error loading logs');
        }
    }

    async loadRecentHostLogs() {
        try {
            console.log('Fetching recent host logs...');
            const hostFilter = document.getElementById('hostFilter')?.value || '';
            let url = `/api/host_logs/recent?hours=${this.currentHostLogHours}&limit=50`;
            if (hostFilter) {
                url += `&hostname=${encodeURIComponent(hostFilter)}`;
            }
            const response = await fetch(url);
            console.log('Host logs response status:', response.status);
            const logs = await response.json();
            console.log('Host logs data:', logs);

            if (response.ok) {
                this.updateHostLogsTable(logs);
            } else {
                this.showTableError('host-logs-table', 'Failed to load host logs');
            }
        } catch (error) {
            console.error('Error loading recent host logs:', error);
            this.showTableError('host-logs-table', 'Network error loading host logs');
        }
    }

    async loadRecentTraces() {
        try {
            const response = await fetch(`/api/traces/recent?hours=${this.currentTraceHours}&limit=50`);
            const traces = await response.json();

            if (response.ok) {
                this.updateTracesTable(traces);
            } else {
                this.showTableError('traces-table', 'Failed to load traces');
            }
        } catch (error) {
            console.error('Error loading recent traces:', error);
            this.showTableError('traces-table', 'Network error loading traces');
        }
    }

    async loadRecentMetrics() {
        try {
            console.log('Loading metrics...');
            const response = await fetch('/api/metrics/recent?hours=1');

            if (!response.ok) {
                throw new Error(`HTTP ${response.status}: ${response.statusText}`);
            }

            const metrics = await response.json();
            console.log('Metrics loaded:', metrics.length, 'items');

            this.updateMetricsTable(metrics);
        } catch (error) {
            console.error('Error loading recent metrics:', error);
            this.showTableError('metrics-table', `Network error: ${error.message}`);
        }
    }

    updateLogsTable(logs) {
        const tbody = document.querySelector('#logs-table tbody');

        if (logs.length === 0) {
            tbody.innerHTML = '<tr><td colspan="4" class="text-center text-muted">No logs found for this time period</td></tr>';
            return;
        }

        tbody.innerHTML = logs.map(log => `
            <tr>
                <td class="timestamp">${this.formatTimestamp(log.timestamp)}</td>
                <td>
                    <span class="badge log-level-${log.level.toLowerCase()}">${log.level}</span>
                </td>
                <td>
                    <span class="badge bg-secondary service-badge">${log.service}</span>
                </td>
                <td class="message-cell" title="${this.escapeHtml(log.message)}">
                    ${this.escapeHtml(this.truncateText(log.message, 100))}
                </td>
            </tr>
        `).join('');
    }

    updateHostLogsTable(logs) {
        const tbody = document.querySelector('#host-logs-table tbody');

        if (logs.length === 0) {
            tbody.innerHTML = '<tr><td colspan="5" class="text-center text-muted">No host logs found for this time period</td></tr>';
            return;
        }

        tbody.innerHTML = logs.map(log => `
            <tr>
                <td class="timestamp">${this.formatTimestamp(log.timestamp)}</td>
                <td>
                    <span class="badge log-level-${log.level.toLowerCase()}">${log.level}</span>
                </td>
                <td>
                    <a href="/host/${log.hostname}" class="badge bg-info text-decoration-none host-link" title="View all logs for ${log.hostname}">
                        <i class="bi bi-server me-1"></i>${log.hostname}
                    </a>
                </td>
                <td>
                    <span class="badge bg-secondary service-badge">${log.service}</span>
                    ${log.tag ? `<small class="text-muted ms-1">[${log.tag}]</small>` : ''}
                </td>
                <td class="message-cell" title="${this.escapeHtml(log.message)}">
                    ${this.escapeHtml(this.truncateText(log.message, 80))}
                </td>
            </tr>
        `).join('');
    }

    updateTracesTable(traces) {
        const tbody = document.querySelector('#traces-table tbody');

        if (traces.length === 0) {
            tbody.innerHTML = '<tr><td colspan="4" class="text-center text-muted">No traces found for this time period</td></tr>';
            return;
        }

        tbody.innerHTML = traces.map(trace => `
            <tr>
                <td class="timestamp">${this.formatTimestamp(trace.finish_time)}</td>
                <td>
                    <span class="badge bg-info service-badge">${trace.service}</span>
                </td>
                <td title="${this.escapeHtml(trace.operation)}">
                    ${this.escapeHtml(this.truncateText(trace.operation, 30))}
                </td>
                <td class="duration">
                    <span class="badge ${this.getDurationBadgeClass(trace.duration_ms)}">
                        ${trace.duration_ms}ms
                    </span>
                </td>
            </tr>
        `).join('');
    }

    updateMetricsTable(metrics) {
        const tbody = document.querySelector('#metrics-table tbody');

        if (!tbody) {
            console.error('Metrics table tbody not found');
            return;
        }

        if (!metrics || metrics.length === 0) {
            tbody.innerHTML = '<tr><td colspan="5" class="text-center text-muted">No metrics found for this time period</td></tr>';
            return;
        }

        try {
            tbody.innerHTML = metrics.map(metric => {
                // Add safety checks for metric properties
                const name = metric.name || 'Unknown';
                const count = metric.count || 0;
                const avgValue = (metric.avg_value !== null && metric.avg_value !== undefined) ? metric.avg_value.toFixed(4) : 'N/A';
                const minValue = (metric.min_value !== null && metric.min_value !== undefined) ? metric.min_value.toFixed(4) : 'N/A';
                const maxValue = (metric.max_value !== null && metric.max_value !== undefined) ? metric.max_value.toFixed(4) : 'N/A';

                return `
                <tr>
                    <td title="${this.escapeHtml(name)}">
                        ${this.escapeHtml(this.truncateText(name, 40))}
                    </td>
                    <td class="metric-value">${this.formatNumber(count)}</td>
                    <td class="metric-value">${avgValue}</td>
                    <td class="metric-value">${minValue}</td>
                    <td class="metric-value">${maxValue}</td>
                </tr>`;
            }).join('');
        } catch (error) {
            console.error('Error updating metrics table:', error);
            tbody.innerHTML = '<tr><td colspan="5" class="text-center text-danger">Error displaying metrics</td></tr>';
        }
    }

    showTableError(tableId, message) {
        const tbody = document.querySelector(`#${tableId} tbody`);
        const colCount = document.querySelectorAll(`#${tableId} thead th`).length;
        tbody.innerHTML = `
            <tr>
                <td colspan="${colCount}" class="text-center text-danger">
                    <i class="bi bi-exclamation-triangle"></i> ${message}
                </td>
            </tr>
        `;
    }

    setStatus(status, text) {
        const indicator = document.getElementById('status-indicator');
        const statusText = document.getElementById('status-text');

        indicator.className = 'bi bi-circle-fill';
        indicator.classList.add(`status-${status}`);
        statusText.textContent = text;
    }

    updateTimestamp() {
        const timestampEl = document.getElementById('timestamp');
        timestampEl.textContent = new Date().toLocaleString();
    }

    startAutoRefresh() {
        setInterval(() => {
            this.loadAllData();
        }, this.refreshInterval);
    }

    // Utility functions
    formatNumber(num) {
        if (num >= 1000000) {
            return (num / 1000000).toFixed(1) + 'M';
        } else if (num >= 1000) {
            return (num / 1000).toFixed(1) + 'K';
        }
        return num.toString();
    }

    formatTimestamp(timestamp) {
        if (!timestamp) return 'N/A';
        const date = new Date(timestamp);
        return date.toLocaleString('en-US', {
            month: '2-digit',
            day: '2-digit',
            hour: '2-digit',
            minute: '2-digit',
            second: '2-digit',
            hour12: false
        });
    }

    getDurationBadgeClass(duration) {
        if (duration > 1000) return 'bg-danger';
        if (duration > 500) return 'bg-warning';
        if (duration > 100) return 'bg-info';
        return 'bg-success';
    }

    truncateText(text, maxLength) {
        if (!text) return '';
        return text.length > maxLength ? text.substring(0, maxLength) + '...' : text;
    }

    escapeHtml(text) {
        if (!text) return '';
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
}

// Global functions for button clicks
function refreshLogs(hours) {
    dashboard.currentLogHours = hours;
    dashboard.loadRecentLogs();

    // Update button states
    document.querySelectorAll('#otel-logs-tab .btn').forEach(btn => {
        btn.classList.remove('active');
    });
    event.target.classList.add('active');
}

function refreshHostLogs(hours) {
    if (hours) {
        dashboard.currentHostLogHours = hours;
        // Update button states
        document.querySelectorAll('#host-logs-tab .btn').forEach(btn => {
            btn.classList.remove('active');
        });
        if (event && event.target) {
            event.target.classList.add('active');
        }
    }
    dashboard.loadRecentHostLogs();
}

function refreshTraces(hours) {
    dashboard.currentTraceHours = hours;
    dashboard.loadRecentTraces();

    // Update button states
    document.querySelectorAll('#traces-table').forEach(table => {
        table.parentElement.querySelectorAll('.btn').forEach(btn => {
            btn.classList.remove('active');
        });
    });
    event.target.classList.add('active');
}

// Initialize dashboard when page loads
let dashboard;
document.addEventListener('DOMContentLoaded', () => {
    console.log('DOM loaded, initializing dashboard...');
    console.log('Chart.js available:', typeof Chart !== 'undefined');
    console.log('Bootstrap available:', typeof bootstrap !== 'undefined');
    dashboard = new Dashboard();
});

// Handle page visibility changes to pause/resume updates
document.addEventListener('visibilitychange', () => {
    if (document.hidden) {
        // Page is hidden, could pause updates here
        console.log('Dashboard hidden, continuing background updates');
    } else {
        // Page is visible, ensure updates continue
        console.log('Dashboard visible, refreshing data');
        dashboard.loadAllData();
    }
});