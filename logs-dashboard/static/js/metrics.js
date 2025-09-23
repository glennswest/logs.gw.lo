// Metrics Dashboard JavaScript
let charts = {};
let metricsData = {
    hosts: [],
    ssd: [],
    timeseries: {}
};

// Chart configurations
const chartDefaults = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
        legend: {
            display: true,
            position: 'top'
        }
    },
    scales: {
        x: {
            type: 'time',
            time: {
                displayFormats: {
                    minute: 'HH:mm',
                    hour: 'HH:mm'
                }
            }
        },
        y: {
            beginAtZero: true
        }
    }
};

// Initialize when DOM is loaded
document.addEventListener('DOMContentLoaded', function() {
    initializeCharts();
    loadMetricsData();

    // Set up auto-refresh
    setInterval(loadMetricsData, 30000); // Refresh every 30 seconds

    // Set up event listeners
    document.getElementById('timeRange').addEventListener('change', loadMetricsData);
    document.getElementById('hostnameFilter').addEventListener('change', loadMetricsData);
});

function initializeCharts() {
    // CPU Chart
    const cpuCtx = document.getElementById('cpuChart').getContext('2d');
    charts.cpu = new Chart(cpuCtx, {
        type: 'line',
        data: {
            datasets: []
        },
        options: {
            ...chartDefaults,
            scales: {
                ...chartDefaults.scales,
                y: {
                    beginAtZero: true,
                    max: 100,
                    ticks: {
                        callback: function(value) {
                            return value + '%';
                        }
                    }
                }
            }
        }
    });

    // Memory Chart
    const memoryCtx = document.getElementById('memoryChart').getContext('2d');
    charts.memory = new Chart(memoryCtx, {
        type: 'line',
        data: {
            datasets: []
        },
        options: {
            ...chartDefaults,
            scales: {
                ...chartDefaults.scales,
                y: {
                    beginAtZero: true,
                    max: 100,
                    ticks: {
                        callback: function(value) {
                            return value + '%';
                        }
                    }
                }
            }
        }
    });

    // Disk Chart
    const diskCtx = document.getElementById('diskChart').getContext('2d');
    charts.disk = new Chart(diskCtx, {
        type: 'line',
        data: {
            datasets: []
        },
        options: {
            ...chartDefaults,
            scales: {
                ...chartDefaults.scales,
                y: {
                    beginAtZero: true,
                    max: 100,
                    ticks: {
                        callback: function(value) {
                            return value + '%';
                        }
                    }
                }
            }
        }
    });

    // Network Chart
    const networkCtx = document.getElementById('networkChart').getContext('2d');
    charts.network = new Chart(networkCtx, {
        type: 'line',
        data: {
            datasets: []
        },
        options: {
            ...chartDefaults,
            scales: {
                ...chartDefaults.scales,
                y: {
                    beginAtZero: true,
                    ticks: {
                        callback: function(value) {
                            return formatBytes(value) + '/s';
                        }
                    }
                }
            }
        }
    });

    // SSD Temperature Chart
    const ssdTempCtx = document.getElementById('ssdTempChart').getContext('2d');
    charts.ssdTemp = new Chart(ssdTempCtx, {
        type: 'line',
        data: {
            datasets: []
        },
        options: {
            ...chartDefaults,
            scales: {
                ...chartDefaults.scales,
                y: {
                    beginAtZero: false,
                    ticks: {
                        callback: function(value) {
                            return value + '°C';
                        }
                    }
                }
            }
        }
    });

    // SSD Wear Chart
    const ssdWearCtx = document.getElementById('ssdWearChart').getContext('2d');
    charts.ssdWear = new Chart(ssdWearCtx, {
        type: 'line',
        data: {
            datasets: []
        },
        options: {
            ...chartDefaults,
            scales: {
                ...chartDefaults.scales,
                y: {
                    beginAtZero: true,
                    max: 100,
                    ticks: {
                        callback: function(value) {
                            return value + '%';
                        }
                    }
                }
            }
        }
    });
}

function loadMetricsData() {
    const timeRange = document.getElementById('timeRange').value;
    const hostname = document.getElementById('hostnameFilter').value;

    // Load host metrics
    loadHostMetrics(timeRange, hostname);

    // Load SSD metrics
    loadSSDMetrics(hostname);

    // Load time series data
    loadTimeSeriesData(timeRange, hostname);
}

function loadHostMetrics(hours = 24, hostname = '') {
    let url = `/api/metrics/hosts?hours=${hours}`;
    if (hostname) {
        url += `&hostname=${hostname}`;
    }

    fetch(url)
        .then(response => response.json())
        .then(data => {
            metricsData.hosts = data;
            updateMetricsSummary(data);
            updateHostnameFilter(data);
        })
        .catch(error => {
            console.error('Error loading host metrics:', error);
            showError('Failed to load host metrics');
        });
}

function loadSSDMetrics(hostname = '') {
    let url = '/api/metrics/ssd';
    if (hostname) {
        url += `?hostname=${hostname}`;
    }

    fetch(url)
        .then(response => response.json())
        .then(data => {
            metricsData.ssd = data;
            updateSSDTable(data);
        })
        .catch(error => {
            console.error('Error loading SSD metrics:', error);
            showError('Failed to load SSD metrics');
        });
}

function loadTimeSeriesData(hours = 24, hostname = '') {
    let url = `/api/metrics/ssd/timeseries?hours=${hours}`;
    if (hostname) {
        url += `&hostname=${hostname}`;
    }

    fetch(url)
        .then(response => response.json())
        .then(data => {
            metricsData.timeseries = data;
            updateAllCharts(data);
        })
        .catch(error => {
            console.error('Error loading time series data:', error);
            showError('Failed to load time series data');
        });
}

function updateMetricsSummary(hostMetrics) {
    const summaryDiv = document.getElementById('metrics-summary');

    if (!hostMetrics || hostMetrics.length === 0) {
        summaryDiv.innerHTML = '<p class="text-muted">No metrics data available</p>';
        return;
    }

    // Calculate aggregated stats
    const totalHosts = [...new Set(hostMetrics.map(m => m.hostname))].length;
    const avgCpu = hostMetrics.reduce((sum, m) => sum + m.cpu_percent, 0) / hostMetrics.length;
    const avgMemory = hostMetrics.reduce((sum, m) => sum + m.memory_percent, 0) / hostMetrics.length;
    const avgDisk = hostMetrics.reduce((sum, m) => sum + m.disk_percent, 0) / hostMetrics.length;

    summaryDiv.innerHTML = `
        <div class="row text-center">
            <div class="col-6">
                <div class="metric-stat">
                    <div class="metric-value">${totalHosts}</div>
                    <div class="metric-label">Hosts</div>
                </div>
            </div>
            <div class="col-6">
                <div class="metric-stat">
                    <div class="metric-value">${avgCpu.toFixed(1)}%</div>
                    <div class="metric-label">Avg CPU</div>
                </div>
            </div>
            <div class="col-6">
                <div class="metric-stat">
                    <div class="metric-value">${avgMemory.toFixed(1)}%</div>
                    <div class="metric-label">Avg Memory</div>
                </div>
            </div>
            <div class="col-6">
                <div class="metric-stat">
                    <div class="metric-value">${avgDisk.toFixed(1)}%</div>
                    <div class="metric-label">Avg Disk</div>
                </div>
            </div>
        </div>
    `;
}

function updateHostnameFilter(hostMetrics) {
    const select = document.getElementById('hostnameFilter');
    const currentValue = select.value;

    // Get unique hostnames
    const hostnames = [...new Set(hostMetrics.map(m => m.hostname))].sort();

    // Clear and repopulate
    select.innerHTML = '<option value="">All Hosts</option>';
    hostnames.forEach(hostname => {
        const option = document.createElement('option');
        option.value = hostname;
        option.textContent = hostname;
        if (hostname === currentValue) {
            option.selected = true;
        }
        select.appendChild(option);
    });
}

function updateSSDTable(ssdMetrics) {
    const tbody = document.getElementById('ssdTable');

    if (!ssdMetrics || ssdMetrics.length === 0) {
        tbody.innerHTML = '<tr><td colspan="8" class="text-center text-muted">No SSD data available</td></tr>';
        return;
    }

    tbody.innerHTML = ssdMetrics.map(ssd => `
        <tr>
            <td>${ssd.hostname}</td>
            <td>${ssd.device}</td>
            <td>${ssd.model || 'Unknown'}</td>
            <td class="${getTemperatureClass(ssd.temperature)}">${ssd.temperature || 'N/A'}</td>
            <td>${ssd.power_on_hours || 'N/A'}</td>
            <td class="${getWearClass(ssd.wear_leveling_count)}">${ssd.wear_leveling_count || 'N/A'}%</td>
            <td class="${getHealthClass(ssd.health_status)}">${ssd.health_status || 'Unknown'}</td>
            <td>${formatTimestamp(ssd.timestamp)}</td>
        </tr>
    `).join('');
}

function updateAllCharts(timeSeriesData) {
    // For now, use host metrics for system charts since SSD timeseries is specific to SSD data
    updateSystemCharts();
    updateSSDCharts(timeSeriesData);
}

function updateSystemCharts() {
    // Group host metrics by hostname and create time series
    const hostData = {};
    metricsData.hosts.forEach(metric => {
        if (!hostData[metric.hostname]) {
            hostData[metric.hostname] = [];
        }
        hostData[metric.hostname].push(metric);
    });

    // Generate colors for each host
    const colors = generateColors(Object.keys(hostData).length);
    let colorIndex = 0;

    // Update CPU Chart
    const cpuDatasets = Object.keys(hostData).map(hostname => ({
        label: hostname,
        data: hostData[hostname].map(m => ({
            x: new Date(m.timestamp),
            y: m.cpu_percent
        })),
        borderColor: colors[colorIndex],
        backgroundColor: colors[colorIndex] + '20',
        tension: 0.1
    }));
    charts.cpu.data.datasets = cpuDatasets;
    charts.cpu.update();

    // Update Memory Chart
    const memoryDatasets = Object.keys(hostData).map(hostname => ({
        label: hostname,
        data: hostData[hostname].map(m => ({
            x: new Date(m.timestamp),
            y: m.memory_percent
        })),
        borderColor: colors[colorIndex],
        backgroundColor: colors[colorIndex] + '20',
        tension: 0.1
    }));
    charts.memory.data.datasets = memoryDatasets;
    charts.memory.update();

    // Update Disk Chart
    const diskDatasets = Object.keys(hostData).map(hostname => ({
        label: hostname,
        data: hostData[hostname].map(m => ({
            x: new Date(m.timestamp),
            y: m.disk_percent
        })),
        borderColor: colors[colorIndex],
        backgroundColor: colors[colorIndex] + '20',
        tension: 0.1
    }));
    charts.disk.data.datasets = diskDatasets;
    charts.disk.update();

    // Update Network Chart (using network_bytes_sent for now)
    const networkDatasets = Object.keys(hostData).map(hostname => ({
        label: hostname + ' (sent)',
        data: hostData[hostname].map(m => ({
            x: new Date(m.timestamp),
            y: m.network_bytes_sent || 0
        })),
        borderColor: colors[colorIndex],
        backgroundColor: colors[colorIndex] + '20',
        tension: 0.1
    }));
    charts.network.data.datasets = networkDatasets;
    charts.network.update();
}

function updateSSDCharts(timeSeriesData) {
    if (!timeSeriesData || timeSeriesData.length === 0) {
        return;
    }

    // Group SSD data by device
    const ssdData = {};
    timeSeriesData.forEach(metric => {
        const key = `${metric.hostname}:${metric.device}`;
        if (!ssdData[key]) {
            ssdData[key] = [];
        }
        ssdData[key].push(metric);
    });

    const colors = generateColors(Object.keys(ssdData).length);
    let colorIndex = 0;

    // Update SSD Temperature Chart
    const tempDatasets = Object.keys(ssdData).map(deviceKey => ({
        label: deviceKey,
        data: ssdData[deviceKey].map(m => ({
            x: new Date(m.timestamp),
            y: m.temperature || 0
        })),
        borderColor: colors[colorIndex++],
        backgroundColor: colors[colorIndex - 1] + '20',
        tension: 0.1
    }));
    charts.ssdTemp.data.datasets = tempDatasets;
    charts.ssdTemp.update();

    // Update SSD Wear Chart
    colorIndex = 0;
    const wearDatasets = Object.keys(ssdData).map(deviceKey => ({
        label: deviceKey,
        data: ssdData[deviceKey].map(m => ({
            x: new Date(m.timestamp),
            y: m.wear_leveling_count || 0
        })),
        borderColor: colors[colorIndex++],
        backgroundColor: colors[colorIndex - 1] + '20',
        tension: 0.1
    }));
    charts.ssdWear.data.datasets = wearDatasets;
    charts.ssdWear.update();
}

// Helper Functions
function generateColors(count) {
    const colors = [
        '#FF6384', '#36A2EB', '#FFCE56', '#4BC0C0',
        '#9966FF', '#FF9F40', '#FF6384', '#C9CBCF',
        '#4BC0C0', '#FF6384', '#36A2EB', '#FFCE56'
    ];

    const result = [];
    for (let i = 0; i < count; i++) {
        result.push(colors[i % colors.length]);
    }
    return result;
}

function formatBytes(bytes) {
    if (bytes === 0) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB', 'TB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
}

function formatTimestamp(timestamp) {
    return new Date(timestamp).toLocaleString();
}

function getTemperatureClass(temp) {
    if (!temp) return '';
    if (temp > 70) return 'text-danger';
    if (temp > 60) return 'text-warning';
    return 'text-success';
}

function getWearClass(wear) {
    if (!wear) return '';
    if (wear > 80) return 'text-danger';
    if (wear > 60) return 'text-warning';
    return 'text-success';
}

function getHealthClass(health) {
    if (!health) return '';
    if (health.toLowerCase().includes('fail') || health.toLowerCase().includes('error')) {
        return 'text-danger';
    }
    if (health.toLowerCase().includes('warn')) {
        return 'text-warning';
    }
    return 'text-success';
}

function showError(message) {
    // Simple error display - could be enhanced with toast notifications
    console.error(message);
}

function refreshMetrics() {
    loadMetricsData();
}

// CSS for metric stats (add to dashboard.css)
const style = document.createElement('style');
style.textContent = `
    .metric-stat {
        margin-bottom: 10px;
    }
    .metric-value {
        font-size: 1.5rem;
        font-weight: bold;
        color: #007bff;
    }
    .metric-label {
        font-size: 0.8rem;
        color: #6c757d;
        text-transform: uppercase;
    }
`;
document.head.appendChild(style);