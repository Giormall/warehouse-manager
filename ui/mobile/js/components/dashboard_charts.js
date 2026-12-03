// Warehouse Manager - Dashboard Charts
// Using Chart.js for visualizations

class DashboardCharts {
    constructor(api) {
        this.api = api;
        this.charts = {};
    }

    // Load Chart.js dynamically
    async loadChartJS() {
        if (window.Chart) return;
        
        return new Promise((resolve, reject) => {
            const script = document.createElement('script');
            script.src = 'https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js';
            script.onload = resolve;
            script.onerror = reject;
            document.head.appendChild(script);
        });
    }

    // Initialize all charts
    async init(container) {
        await this.loadChartJS();
        
        container.innerHTML = `
            <div class="charts-container">
                <div class="chart-row">
                    <div class="chart-card">
                        <h4>[CHART] Πωλήσεις ανά Μήνα</h4>
                        <canvas id="salesChart"></canvas>
                    </div>
                    <div class="chart-card">
                        <h4>[PKG] Κατάσταση Αποθήκης</h4>
                        <canvas id="stockChart"></canvas>
                    </div>
                </div>
                <div class="chart-row">
                    <div class="chart-card">
                        <h4>[CLIP] Προσφορές ανά Status</h4>
                        <canvas id="quotationsChart"></canvas>
                    </div>
                    <div class="chart-card">
                        <h4> Top Κατηγορίες</h4>
                        <canvas id="categoriesChart"></canvas>
                    </div>
                </div>
            </div>
        `;

        this.addStyles();
        await this.loadData();
    }

    // Load chart data from API
    async loadData() {
        try {
            const data = await this.api.get('/api/dashboard/charts');
            this.renderCharts(data);
        } catch (error) {
            console.error('Chart data error:', error);
            this.renderDemoCharts();
        }
    }

    // Render charts with real data
    renderCharts(data) {
        this.renderSalesChart(data.sales || []);
        this.renderStockChart(data.stock || {});
        this.renderQuotationsChart(data.quotations || {});
        this.renderCategoriesChart(data.categories || []);
    }

    // Demo charts if no data
    renderDemoCharts() {
        this.renderSalesChart([
            {month: 'Ιαν', value: 12},
            {month: 'Φεβ', value: 19},
            {month: 'Μαρ', value: 15},
            {month: 'Απρ', value: 25},
            {month: 'Μάι', value: 22},
            {month: 'Ιουν', value: 30}
        ]);
        this.renderStockChart({stock: 45, sold: 30, installed: 20, service: 5});
        this.renderQuotationsChart({draft: 5, sent: 8, accepted: 12, rejected: 3});
        this.renderCategoriesChart([
            {name: 'Κάμερες', count: 45},
            {name: 'DVR', count: 30},
            {name: 'Συναγερμοί', count: 25},
            {name: 'Αισθητήρες', count: 20}
        ]);
    }

    // Sales Line Chart
    renderSalesChart(data) {
        const ctx = document.getElementById('salesChart');
        if (!ctx) return;

        if (this.charts.sales) this.charts.sales.destroy();

        this.charts.sales = new Chart(ctx, {
            type: 'line',
            data: {
                labels: data.map(d => d.month),
                datasets: [{
                    label: 'Πωλήσεις',
                    data: data.map(d => d.value),
                    borderColor: '#ffd700',
                    backgroundColor: 'rgba(255, 215, 0, 0.1)',
                    tension: 0.4,
                    fill: true
                }]
            },
            options: this.getChartOptions('Πωλήσεις')
        });
    }

    // Stock Doughnut Chart
    renderStockChart(data) {
        const ctx = document.getElementById('stockChart');
        if (!ctx) return;

        if (this.charts.stock) this.charts.stock.destroy();

        const labels = {
            stock: 'Απόθεμα',
            sold: 'Πωλημένα',
            installed: 'Εγκατεστημένα',
            service: 'Service'
        };

        this.charts.stock = new Chart(ctx, {
            type: 'doughnut',
            data: {
                labels: Object.keys(data).map(k => labels[k] || k),
                datasets: [{
                    data: Object.values(data),
                    backgroundColor: ['#4ade80', '#fbbf24', '#60a5fa', '#f87171'],
                    borderWidth: 0
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'bottom',
                        labels: { color: '#888', font: { size: 11 } }
                    }
                }
            }
        });
    }

    // Quotations Bar Chart
    renderQuotationsChart(data) {
        const ctx = document.getElementById('quotationsChart');
        if (!ctx) return;

        if (this.charts.quotations) this.charts.quotations.destroy();

        const labels = {
            draft: 'Πρόχειρα',
            sent: 'Απεσταλμένα',
            accepted: 'Αποδεκτά',
            rejected: 'Απορριφθέντα'
        };

        this.charts.quotations = new Chart(ctx, {
            type: 'bar',
            data: {
                labels: Object.keys(data).map(k => labels[k] || k),
                datasets: [{
                    data: Object.values(data),
                    backgroundColor: ['#64748b', '#60a5fa', '#4ade80', '#f87171'],
                    borderRadius: 8
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { display: false } },
                scales: {
                    y: { beginAtZero: true, grid: { color: 'rgba(255,255,255,0.1)' }, ticks: { color: '#888' } },
                    x: { grid: { display: false }, ticks: { color: '#888' } }
                }
            }
        });
    }

    // Categories Horizontal Bar
    renderCategoriesChart(data) {
        const ctx = document.getElementById('categoriesChart');
        if (!ctx) return;

        if (this.charts.categories) this.charts.categories.destroy();

        this.charts.categories = new Chart(ctx, {
            type: 'bar',
            data: {
                labels: data.map(d => d.name),
                datasets: [{
                    data: data.map(d => d.count),
                    backgroundColor: '#ffd700',
                    borderRadius: 8
                }]
            },
            options: {
                indexAxis: 'y',
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { display: false } },
                scales: {
                    x: { beginAtZero: true, grid: { color: 'rgba(255,255,255,0.1)' }, ticks: { color: '#888' } },
                    y: { grid: { display: false }, ticks: { color: '#888' } }
                }
            }
        });
    }

    // Common chart options
    getChartOptions(title) {
        return {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { display: false },
                title: { display: false }
            },
            scales: {
                y: { beginAtZero: true, grid: { color: 'rgba(255,255,255,0.1)' }, ticks: { color: '#888' } },
                x: { grid: { display: false }, ticks: { color: '#888' } }
            }
        };
    }

    // Add styles
    addStyles() {
        if (document.getElementById('charts-styles')) return;

        const style = document.createElement('style');
        style.id = 'charts-styles';
        style.textContent = `
            .charts-container { padding: 15px; }
            .chart-row { display: grid; grid-template-columns: 1fr 1fr; gap: 15px; margin-bottom: 15px; }
            @media (max-width: 600px) { .chart-row { grid-template-columns: 1fr; } }
            .chart-card { background: var(--card-bg, #132f4c); border-radius: 12px; padding: 15px; }
            .chart-card h4 { margin: 0 0 15px; color: var(--text-primary, #fff); font-size: 14px; }
            .chart-card canvas { height: 200px !important; }
        `;
        document.head.appendChild(style);
    }

    // Refresh charts
    async refresh() {
        await this.loadData();
    }

    // Destroy all charts
    destroy() {
        Object.values(this.charts).forEach(chart => chart?.destroy());
        this.charts = {};
    }
}

window.DashboardCharts = DashboardCharts;
