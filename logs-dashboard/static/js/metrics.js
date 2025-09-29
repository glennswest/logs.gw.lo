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
    // Delay initialization to ensure Chart.js and date adapter are fully loaded
    setTimeout(() => {
        try {
            initializeCharts();
            loadMetricsData();
        } catch (error) {
            console.error('Failed to initialize charts:', error);
        }
    }, 100);

    // Set up auto-refresh
    setInterval(loadMetricsData, 30000); // Refresh every 30 seconds

    // Set up event listeners
    document.getElementById('timeRange').addEventListener('change', loadMetricsData);
    document.getElementById('hostnameFilter').addEventListener('change', loadMetricsData);
});

function initializeCharts() {
    // CPU Chart
    const cpuCanvas = document.getElementById('cpuChart');
    if (!cpuCanvas) {
        console.error('cpuChart canvas element not found');
        return;
    }
    const cpuCtx = cpuCanvas.getContext('2d');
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
    const memoryCanvas = document.getElementById('memoryChart');
    if (!memoryCanvas) {
        console.error('memoryChart canvas element not found');
        return;
    }
    const memoryCtx = memoryCanvas.getContext('2d');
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
    const diskCanvas = document.getElementById('diskChart');
    if (!diskCanvas) {
        console.error('diskChart canvas element not found');
        return;
    }
    const diskCtx = diskCanvas.getContext('2d');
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
    const networkCanvas = document.getElementById('networkChart');
    if (!networkCanvas) {
        console.error('networkChart canvas element not found');
        return;
    }
    const networkCtx = networkCanvas.getContext('2d');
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
    const ssdTempCanvas = document.getElementById('ssdTempChart');
    if (!ssdTempCanvas) {
        console.error('ssdTempChart canvas element not found');
        return;
    }
    const ssdTempCtx = ssdTempCanvas.getContext('2d');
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
            },
            elements: {
                line: {
                    tension: 0.3 // Default tension for smoother lines
                },
                point: {
                    radius: 2, // Smaller default points
                    hoverRadius: 4
                }
            },
            interaction: {
                intersect: false,
                mode: 'index'
            }
        }
    });

    // SSD Wear Chart
    const ssdWearCanvas = document.getElementById('ssdWearChart');
    if (!ssdWearCanvas) {
        console.error('ssdWearChart canvas element not found');
        return;
    }
    const ssdWearCtx = ssdWearCanvas.getContext('2d');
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

    // SSD Power On Hours Chart
    const ssdPowerCanvas = document.getElementById('ssdPowerChart');
    if (ssdPowerCanvas) {
        const ssdPowerCtx = ssdPowerCanvas.getContext('2d');
        charts.ssdPower = new Chart(ssdPowerCtx, {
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
                                return value.toLocaleString() + 'h';
                            }
                        }
                    }
                }
            }
        });
    }

    // SSD Health Status Chart (bar chart)
    const ssdHealthCanvas = document.getElementById('ssdHealthChart');
    if (ssdHealthCanvas) {
        const ssdHealthCtx = ssdHealthCanvas.getContext('2d');
        charts.ssdHealth = new Chart(ssdHealthCtx, {
            type: 'bar',
            data: {
                labels: [],
                datasets: []
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'top'
                    }
                },
                scales: {
                    x: {
                        stacked: false
                    },
                    y: {
                        beginAtZero: true,
                        ticks: {
                            stepSize: 1,
                            callback: function(value) {
                                return value + ' drives';
                            }
                        }
                    }
                }
            }
        });
    }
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
    // Load system metrics time series data for charts
    let url = `/api/metrics/system/timeseries?hours=${hours}`;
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
        tbody.innerHTML = '<tr><td colspan="9" class="text-center text-muted">No SSD data available</td></tr>';
        updateSSDSummaryCards([]);
        return;
    }

    // Load temperature statistics
    loadTemperatureStats().then(tempStats => {
        const tempStatsMap = {};
        tempStats.forEach(stat => {
            const key = `${stat.hostname}:${stat.device}`;
            tempStatsMap[key] = stat;
        });

        tbody.innerHTML = ssdMetrics.map(ssd => {
            const key = `${ssd.hostname}:${ssd.device}`;
            const tempStat = tempStatsMap[key] || {};

            return `
                <tr>
                    <td>${ssd.hostname}</td>
                    <td>
                        <a href="/ssd/${ssd.hostname}/${ssd.device}" class="text-decoration-none">
                            ${ssd.device}
                        </a>
                    </td>
                    <td>${ssd.model || 'Unknown'}</td>
                    <td class="text-muted small">${ssd.serial_number || 'N/A'}</td>
                    <td class="text-muted small">${ssd.firmware_version || 'N/A'}</td>
                    <td class="${getTemperatureClass(ssd.temperature)}">${ssd.temperature || 'N/A'}°C</td>
                    <td>${ssd.power_on_hours || 'N/A'}</td>
                    <td class="${getWearClass(ssd.wear_leveling_count)}">${ssd.wear_leveling_count || 'N/A'}%</td>
                    <td class="${getHealthClass(ssd.health_status)}">${ssd.health_status || 'Unknown'}</td>
                </tr>
            `;
        }).join('');

        // Update summary cards
        updateSSDSummaryCards(ssdMetrics);
    }).catch(error => {
        console.error('Error loading temperature stats:', error);
        // Fallback to basic table without temperature stats
        tbody.innerHTML = ssdMetrics.map(ssd => `
            <tr>
                <td>${ssd.hostname}</td>
                <td>
                    <a href="/ssd/${ssd.hostname}/${ssd.device}" class="text-decoration-none">
                        ${ssd.device}
                    </a>
                </td>
                <td>${ssd.model || 'Unknown'}</td>
                <td class="text-muted small">${ssd.serial_number || 'N/A'}</td>
                <td class="text-muted small">${ssd.firmware_version || 'N/A'}</td>
                <td class="${getTemperatureClass(ssd.temperature)}">${ssd.temperature || 'N/A'}°C</td>
                <td>${ssd.power_on_hours || 'N/A'}</td>
                <td class="${getWearClass(ssd.wear_leveling_count)}">${ssd.wear_leveling_count || 'N/A'}%</td>
                <td class="${getHealthClass(ssd.health_status)}">${ssd.health_status || 'Unknown'}</td>
            </tr>
        `).join('');
        updateSSDSummaryCards(ssdMetrics);
    });
}

function loadTemperatureStats() {
    return fetch('/api/ssd/temperature-stats')
        .then(response => response.json())
        .catch(error => {
            console.error('Error loading temperature stats:', error);
            return [];
        });
}

function updateSSDSummaryCards(ssdMetrics) {
    const totalCount = ssdMetrics.length;
    const healthyCount = ssdMetrics.filter(ssd =>
        ssd.health_status && ssd.health_status.toLowerCase().includes('pass')
    ).length;

    // Calculate averages (only for drives with data)
    const validTemps = ssdMetrics.filter(ssd => ssd.temperature && ssd.temperature !== 'N/A');
    const avgTemp = validTemps.length > 0
        ? (validTemps.reduce((sum, ssd) => sum + parseFloat(ssd.temperature), 0) / validTemps.length).toFixed(1)
        : 'N/A';

    const validWear = ssdMetrics.filter(ssd => ssd.wear_leveling_count && ssd.wear_leveling_count !== 'N/A');
    const avgWear = validWear.length > 0
        ? (validWear.reduce((sum, ssd) => sum + parseFloat(ssd.wear_leveling_count), 0) / validWear.length).toFixed(1)
        : 'N/A';

    // Update the summary cards
    document.getElementById('totalSSDCount').textContent = totalCount;
    document.getElementById('healthySSDCount').textContent = healthyCount;
    document.getElementById('avgSSDTemp').textContent = avgTemp === 'N/A' ? avgTemp : avgTemp + '°C';
    document.getElementById('avgSSDWear').textContent = avgWear === 'N/A' ? avgWear : avgWear + '%';
}

function updateAllCharts(timeSeriesData) {
    // Use the new system timeseries data for system charts
    updateSystemCharts(timeSeriesData);

    // Load SSD data separately since it comes from a different API
    loadSSDTimeSeriesData();
}

function loadSSDTimeSeriesData(hours = 24, hostname = '') {
    // Load SSD-specific time series data for SSD charts
    let url = `/api/metrics/ssd/timeseries?hours=${hours}`;
    if (hostname) {
        url += `&hostname=${hostname}`;
    }

    fetch(url)
        .then(response => response.json())
        .then(data => {
            updateSSDCharts(data);
        })
        .catch(error => {
            console.error('Error loading SSD time series data:', error);
            // Don't show error for SSD data since it might not be available
        });
}

function updateSystemCharts(timeSeriesData) {
    if (!timeSeriesData || typeof timeSeriesData !== 'object') {
        console.log('No time series data available for charts');
        return;
    }

    // Generate colors for datasets
    const colors = ['#007bff', '#28a745', '#ffc107', '#dc3545', '#6f42c1', '#20c997'];

    // Update CPU Chart
    if (timeSeriesData['system.cpu.utilization'] && charts.cpu) {
        const cpuDatasets = Object.keys(timeSeriesData['system.cpu.utilization']).map((hostname, index) => {
            const hostData = timeSeriesData['system.cpu.utilization'][hostname];
            return {
                label: hostname,
                data: hostData.data,
                borderColor: colors[index % colors.length],
                backgroundColor: colors[index % colors.length] + '20',
                tension: 0.1
            };
        });
        charts.cpu.data.datasets = cpuDatasets;
        charts.cpu.update();
    }

    // Update Memory Chart
    if (timeSeriesData['system.memory.utilization'] && charts.memory) {
        const memoryDatasets = Object.keys(timeSeriesData['system.memory.utilization']).map((hostname, index) => {
            const hostData = timeSeriesData['system.memory.utilization'][hostname];
            return {
                label: hostname,
                data: hostData.data,
                borderColor: colors[index % colors.length],
                backgroundColor: colors[index % colors.length] + '20',
                tension: 0.1
            };
        });
        charts.memory.data.datasets = memoryDatasets;
        charts.memory.update();
    }

    // Update Disk Chart
    if (timeSeriesData['system.filesystem.utilization'] && charts.disk) {
        const diskDatasets = Object.keys(timeSeriesData['system.filesystem.utilization']).map((hostname, index) => {
            const hostData = timeSeriesData['system.filesystem.utilization'][hostname];
            return {
                label: hostname,
                data: hostData.data,
                borderColor: colors[index % colors.length],
                backgroundColor: colors[index % colors.length] + '20',
                tension: 0.1
            };
        });
        charts.disk.data.datasets = diskDatasets;
        charts.disk.update();
    }

    // Update Network Chart
    if (timeSeriesData['system.network.io'] && charts.network) {
        const networkDatasets = Object.keys(timeSeriesData['system.network.io']).map((hostname, index) => {
            const hostData = timeSeriesData['system.network.io'][hostname];
            return {
                label: hostname,
                data: hostData.data,
                borderColor: colors[index % colors.length],
                backgroundColor: colors[index % colors.length] + '20',
                tension: 0.1
            };
        });
        charts.network.data.datasets = networkDatasets;
        charts.network.update();
    }
}

function updateSSDCharts(timeSeriesData) {
    if (!timeSeriesData ||
        (Array.isArray(timeSeriesData) && timeSeriesData.length === 0) ||
        (typeof timeSeriesData === 'object' && Object.keys(timeSeriesData).length === 0)) {
        console.log('No SSD time series data available');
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
    if (charts.ssdTemp) {
        const tempDatasets = Object.keys(ssdData).map(deviceKey => {
            // Filter and sort temperature data for smoother lines
            const rawTempPoints = ssdData[deviceKey]
                .filter(m => m.temperature != null && m.temperature > 0) // Only include valid temperatures
                .sort((a, b) => new Date(a.timestamp) - new Date(b.timestamp)) // Ensure proper time ordering
                .map(m => ({
                    x: new Date(m.timestamp),
                    y: m.temperature
                }));

            // Apply stronger moving average for much smoother visualization (window of 20 points)
            const smoothedPoints = [];
            const windowSize = 20;

            for (let i = 0; i < rawTempPoints.length; i++) {
                const start = Math.max(0, i - Math.floor(windowSize / 2));
                const end = Math.min(rawTempPoints.length, i + Math.floor(windowSize / 2) + 1);
                const window = rawTempPoints.slice(start, end);

                // Weighted moving average - give more weight to recent points
                let weightedSum = 0;
                let weightTotal = 0;

                for (let j = 0; j < window.length; j++) {
                    const weight = j + 1; // Linear weight: 1, 2, 3, ...
                    weightedSum += window[j].y * weight;
                    weightTotal += weight;
                }

                const avgTemp = weightedSum / weightTotal;

                smoothedPoints.push({
                    x: rawTempPoints[i].x,
                    y: Math.round(avgTemp * 10) / 10 // Round to 1 decimal place
                });
            }

            return {
                label: deviceKey,
                data: smoothedPoints,
                borderColor: colors[colorIndex++],
                backgroundColor: colors[colorIndex - 1] + '20',
                tension: 0.4, // Higher tension for even smoother curves
                pointRadius: 1, // Very small points for cleaner look
                pointHoverRadius: 4, // Slightly larger on hover
                borderWidth: 2,
                fill: false
            };
        });
        charts.ssdTemp.data.datasets = tempDatasets;
        charts.ssdTemp.update();
    }

    // Update SSD Wear Chart
    if (charts.ssdWear) {
        colorIndex = 0;
        const wearDatasets = Object.keys(ssdData).map(deviceKey => {
            // Filter and sort wear data for smoother lines
            const wearPoints = ssdData[deviceKey]
                .filter(m => m.wear_leveling_count != null && m.wear_leveling_count >= 0) // Include 0 wear but not null
                .sort((a, b) => new Date(a.timestamp) - new Date(b.timestamp)) // Ensure proper time ordering
                .map(m => ({
                    x: new Date(m.timestamp),
                    y: m.wear_leveling_count
                }));

            return {
                label: deviceKey,
                data: wearPoints,
                borderColor: colors[colorIndex++],
                backgroundColor: colors[colorIndex - 1] + '20',
                tension: 0.3, // Increased tension for smoother curves
                pointRadius: 2, // Smaller points
                pointHoverRadius: 4, // Slightly larger on hover
                borderWidth: 2,
                fill: false
            };
        });
        charts.ssdWear.data.datasets = wearDatasets;
        charts.ssdWear.update();
    }

    // Update SSD Power On Hours Chart
    if (charts.ssdPower) {
        colorIndex = 0;
        const powerDatasets = Object.keys(ssdData).map(deviceKey => {
            // Filter and sort power data for smoother lines
            const powerPoints = ssdData[deviceKey]
                .filter(m => m.power_on_hours != null && m.power_on_hours >= 0) // Include 0 hours but not null
                .sort((a, b) => new Date(a.timestamp) - new Date(b.timestamp)) // Ensure proper time ordering
                .map(m => ({
                    x: new Date(m.timestamp),
                    y: m.power_on_hours
                }));

            return {
                label: deviceKey,
                data: powerPoints,
                borderColor: colors[colorIndex++],
                backgroundColor: colors[colorIndex - 1] + '20',
                tension: 0.3, // Increased tension for smoother curves
                pointRadius: 2, // Smaller points
                pointHoverRadius: 4, // Slightly larger on hover
                borderWidth: 2,
                fill: false
            };
        });
        charts.ssdPower.data.datasets = powerDatasets;
        charts.ssdPower.update();
    }

    // Update SSD Health Status Chart (doughnut chart)
    if (charts.ssdHealth) {
        updateSSDHealthChart(timeSeriesData);
    }
}

function updateSSDHealthChart(timeSeriesData) {
    // Use the current SSD data instead of time series for health status
    fetch('/api/metrics/ssd')
        .then(response => response.json())
        .then(ssdData => {
            // Count drives by host for a more informative display
            const hostCounts = {};
            let allHealthy = true;

            ssdData.forEach(ssd => {
                const hostname = ssd.hostname;
                if (!hostCounts[hostname]) {
                    hostCounts[hostname] = { healthy: 0, failed: 0, total: 0 };
                }

                const status = ssd.health_status || 'Unknown';
                hostCounts[hostname].total++;

                if (status.toLowerCase().includes('pass')) {
                    hostCounts[hostname].healthy++;
                } else {
                    hostCounts[hostname].failed++;
                    allHealthy = false;
                }
            });

            // Create chart showing drives per host
            const labels = Object.keys(hostCounts);
            const healthyData = labels.map(host => hostCounts[host].healthy);
            const failedData = labels.map(host => hostCounts[host].failed);

            if (allHealthy) {
                // All drives healthy - show just healthy count per host
                charts.ssdHealth.data.labels = labels;
                charts.ssdHealth.data.datasets = [{
                    label: 'Healthy Drives',
                    data: healthyData,
                    backgroundColor: '#28a745',
                    borderWidth: 2,
                    borderColor: '#fff'
                }];
            } else {
                // Some drives not healthy - show both
                charts.ssdHealth.data.labels = labels;
                charts.ssdHealth.data.datasets = [
                    {
                        label: 'Healthy',
                        data: healthyData,
                        backgroundColor: '#28a745',
                        borderWidth: 1,
                        borderColor: '#fff'
                    },
                    {
                        label: 'Failed/Warning',
                        data: failedData,
                        backgroundColor: '#dc3545',
                        borderWidth: 1,
                        borderColor: '#fff'
                    }
                ];
            }

            // Update chart options for better display
            charts.ssdHealth.options.plugins.tooltip = {
                callbacks: {
                    label: function(context) {
                        const hostname = context.label;
                        const hostData = hostCounts[hostname];
                        return `${context.dataset.label}: ${context.parsed} of ${hostData.total} drives`;
                    }
                }
            };

            charts.ssdHealth.update();
        })
        .catch(error => {
            console.error('Error loading SSD data for health chart:', error);
        });
}

function getHealthStatusColor(status) {
    if (!status) return '#6c757d';
    const statusLower = status.toLowerCase();
    if (statusLower.includes('pass')) return '#28a745';
    if (statusLower.includes('fail')) return '#dc3545';
    if (statusLower.includes('warn')) return '#ffc107';
    return '#6c757d';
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