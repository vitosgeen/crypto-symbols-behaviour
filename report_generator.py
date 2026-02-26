import json
import os
from datetime import datetime

def generate_html_report(summary_data, correlation_data, output_path="correlation_report.html", prediction_data=None):
    """
    Generates a modern, glassmorphic HTML report for crypto symbol correlation analysis.
    """
    
    # Prepare data for Chart.js
    pump_features_all = sorted(correlation_data.get('target_pump', {}).items(), key=lambda x: abs(x[1]), reverse=True)
    
    feature_labels = [f[0] for f in pump_features_all]
    pump_values = [correlation_data.get('target_pump', {}).get(f, 0) for f in feature_labels]
    dump_values = [correlation_data.get('target_dump', {}).get(f, 0) for f in feature_labels]

    # Convert everything to standard Python types to avoid JSON serialization errors
    def clean_data(obj):
        if isinstance(obj, dict):
            return {k: clean_data(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [clean_data(v) for v in obj]
        elif hasattr(obj, 'item'): # numpy types
            return obj.item()
        elif isinstance(obj, (float, int, str, bool)) or obj is None:
            return obj
        else:
            return str(obj)

    summary_json = json.dumps(clean_data(summary_data))
    labels_json = json.dumps(clean_data(feature_labels))
    pump_json = json.dumps(clean_data(pump_values))
    dump_json = json.dumps(clean_data(dump_values))
    
    # Prediction time-series data
    if prediction_data:
        # Limit to last 2000 points for performance
        viz_data = prediction_data[-2000:] if len(prediction_data) > 2000 else prediction_data
        time_labels = [d['Time'] for d in viz_data]
        price_vals = [d['Price'] for d in viz_data]
        pump_prob_vals = [d['pump_prob'] for d in viz_data]
        dump_prob_vals = [d['dump_prob'] for d in viz_data]
        
        # Ground Truth Patterns (markers on price chart)
        target_pump_markers = [d['Price'] if d.get('target_pump') == 1 else None for d in viz_data]
        target_dump_markers = [d['Price'] if d.get('target_dump') == 1 else None for d in viz_data]
        
        preds_json = json.dumps({
            'times': time_labels,
            'prices': price_vals,
            'pumps': pump_prob_vals,
            'dumps': dump_prob_vals,
            'target_pumps': target_pump_markers,
            'target_dumps': target_dump_markers
        })
    else:
        preds_json = "null"
    
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>TPA Correlation Report - {timestamp}</title>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.js"></script>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;600;700&family=Outfit:wght@400;600;800&display=swap" rel="stylesheet">
    <style>
        :root {{
            --bg-color: #05070a;
            --glass-bg: rgba(255, 255, 255, 0.03);
            --glass-border: rgba(255, 255, 255, 0.08);
            --accent-primary: #00f2ff;
            --accent-secondary: #7000ff;
            --pump-color: #00ff95;
            --dump-color: #ff4d4d;
            --text-main: #e0e0e0;
            --text-dim: #a0a0a0;
        }}

        * {{
            box-sizing: border-box;
            margin: 0;
            padding: 0;
        }}

        body {{
            background-color: var(--bg-color);
            color: var(--text-main);
            font-family: 'Inter', sans-serif;
            line-height: 1.6;
            overflow-x: hidden;
            background-image: 
                radial-gradient(circle at 10% 20%, rgba(112, 0, 255, 0.05) 0%, transparent 40%),
                radial-gradient(circle at 90% 80%, rgba(0, 242, 255, 0.05) 0%, transparent 40%);
        }}

        h1, h2, h3 {{
            font-family: 'Outfit', sans-serif;
            font-weight: 800;
        }}

        .container {{
            max-width: 1200px;
            margin: 0 auto;
            padding: 40px 20px;
        }}

        header {{
            margin-bottom: 60px;
            text-align: center;
        }}

        header h1 {{
            font-size: 3.5rem;
            margin-bottom: 10px;
            background: linear-gradient(135deg, var(--accent-primary), var(--accent-secondary));
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            letter-spacing: -1px;
        }}

        header p {{
            color: var(--text-dim);
            font-size: 1.1rem;
        }}

        .grid {{
            display: grid;
            grid-template-columns: 1fr;
            gap: 30px;
            margin-bottom: 40px;
        }}

        @media (min-width: 1024px) {{
            .grid-2 {{
                grid-template-columns: 1fr 1fr;
            }}
        }}

        .card {{
            background: var(--glass-bg);
            backdrop-filter: blur(12px);
            -webkit-backdrop-filter: blur(12px);
            border: 1px solid var(--glass-border);
            border-radius: 24px;
            padding: 30px;
            box-shadow: 0 8px 32px rgba(0, 0, 0, 0.3);
            transition: transform 0.3s ease, border-color 0.3s ease;
        }}

        .card h2 {{
            font-size: 1.8rem;
            margin-bottom: 25px;
            display: flex;
            align-items: center;
            gap: 12px;
        }}

        .table-container {{
            overflow-x: auto;
        }}

        table {{
            width: 100%;
            border-collapse: collapse;
            font-size: 0.95rem;
        }}

        th {{
            text-align: left;
            padding: 15px;
            color: var(--text-dim);
            border-bottom: 1px solid var(--glass-border);
            font-weight: 600;
            text-transform: uppercase;
            font-size: 0.8rem;
            letter-spacing: 1px;
        }}

        td {{
            padding: 15px;
            border-bottom: 1px solid var(--glass-border);
        }}

        tr:last-child td {{
            border-bottom: none;
        }}

        .chart-wrapper {{
            position: relative;
            height: 400px;
            width: 100%;
        }}

        .chart-wrapper-large {{
            height: 500px;
        }}

        .symbol-badge {{
            font-weight: 700;
            color: var(--accent-primary);
            cursor: pointer;
            padding: 4px 8px;
            border-bottom: 2px solid var(--accent-primary);
            border-radius: 4px;
            transition: all 0.2s;
        }}

        .symbol-badge:hover {{
            color: #fff;
            background: rgba(0, 242, 255, 0.1);
            border-radius: 4px;
        }}

        /* Modal Styles */
        .modal {{
            display: none;
            position: fixed;
            z-index: 1000;
            left: 0;
            top: 0;
            width: 100%;
            height: 100%;
            background-color: rgba(5, 7, 10, 0.9);
            backdrop-filter: blur(8px);
        }}

        .modal-content {{
            background: var(--bg-color);
            margin: 5% auto;
            padding: 40px;
            border: 1px solid var(--glass-border);
            width: 80%;
            max-width: 900px;
            border-radius: 32px;
            box-shadow: 0 25px 50px -12px rgba(0, 0, 0, 0.5);
            position: relative;
        }}

        .close-modal {{
            position: absolute;
            right: 25px;
            top: 20px;
            color: var(--text-dim);
            font-size: 28px;
            font-weight: bold;
            cursor: pointer;
        }}

        .close-modal:hover {{
            color: #fff;
        }}

        .modal-header {{
            margin-bottom: 30px;
        }}

        .modal-grid {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 20px;
        }}

        .template-card {{
            background: rgba(255, 255, 255, 0.02);
            border-radius: 20px;
            padding: 20px;
            border: 1px solid var(--glass-border);
        }}

        .template-card h3 {{
            font-size: 1.2rem;
            margin-bottom: 15px;
        }}

        .template-row {{
            display: flex;
            justify-content: space-between;
            padding: 8px 0;
            border-bottom: 1px solid rgba(255, 255, 255, 0.03);
            font-size: 0.85rem;
        }}

        .template-label {{ color: var(--text-dim); }}
        .template-val {{ font-weight: 600; font-family: monospace; }}
        .diff-up {{ color: var(--pump-color); }}
        .diff-down {{ color: var(--dump-color); }}

        footer {{
            text-align: center;
            margin-top: 80px;
            color: var(--text-dim);
            padding-bottom: 40px;
            font-size: 0.9rem;
        }}
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>MARKET BEHAVIOUR</h1>
            <p>TradeLog Pattern Analyzer • Predictive Analytics Report</p>
            <p style="margin-top: 5px; font-size: 0.9rem;">Generated: {timestamp}</p>
        </header>

        <section id="prediction-section" class="grid" style="display: none;">
            <div class="card">
                <h2>Predictive Waves</h2>
                <div class="chart-wrapper chart-wrapper-large">
                    <canvas id="predictionChart"></canvas>
                </div>
            </div>
        </section>

        <section class="grid grid-2">
            <div class="card">
                <h2>Pump Correlation</h2>
                <div class="chart-wrapper">
                    <canvas id="pumpChart"></canvas>
                </div>
            </div>
            <div class="card">
                <h2>Dump Correlation</h2>
                <div class="chart-wrapper">
                    <canvas id="dumpChart"></canvas>
                </div>
            </div>
        </section>

        <section class="grid">
            <div class="card">
                <h2>Symbol Summary <span style="font-size: 0.9rem; font-weight: normal; color: var(--text-dim); margin-left: 10px;">(Click symbol to view Pre-Event Template)</span></h2>
                <div class="table-container">
                    <table>
                        <thead>
                            <tr>
                                <th>Symbol</th>
                                <th>Rows</th>
                                <th>Pumps</th>
                                <th>Dumps</th>
                                <th>Pump %</th>
                                <th>Analysis</th>
                            </tr>
                        </thead>
                        <tbody id="summaryBody">
                        </tbody>
                    </table>
                </div>
            </div>
        </section>

        <!-- Symbol Template Modal -->
        <div id="templateModal" class="modal">
            <div class="modal-content">
                <span class="close-modal" id="closeModal">&times;</span>
                <div class="modal-header">
                    <h2 id="modalSymbolTitle">SYMBOL TEMPLATE</h2>
                    <p id="modalSymbolSubtitle" style="color: var(--text-dim);">Average feature values preceding pump and dump events</p>
                </div>
                <div class="modal-grid">
                    <div class="template-card">
                        <h3 style="color: var(--pump-color);">Ideal Pump Template</h3>
                        <div id="pumpTemplateList"></div>
                    </div>
                    <div class="template-card">
                        <h3 style="color: var(--dump-color);">Ideal Dump Template</h3>
                        <div id="dumpTemplateList"></div>
                    </div>
                </div>
                <div style="margin-top: 30px; font-size: 0.8rem; color: var(--text-dim); text-align: center;">
                    * Values shown are averages. Percentage indicates difference from symbol's overall mean.
                </div>
            </div>
        </div>

        <footer>
            &copy; {datetime.now().year} TPA Intelligence System • Automated Analysis Report
        </footer>
    </div>

    <script>
        document.addEventListener('DOMContentLoaded', function() {{
            if (typeof Chart === 'undefined') {{
                console.error("Chart.js failed to load. Visualization disabled.");
                const containers = document.querySelectorAll('.chart-wrapper');
                containers.forEach(c => {{
                    c.innerHTML = '<div style="display:flex;align-items:center;justify-content:center;height:100%;color:var(--text-dim);border:1px dashed var(--glass-border);border-radius:12px;padding:20px;text-align:center;">Waiting for Chart.js library... <br>Check your internet connection or CDN availability.</div>';
                }});
                return;
            }}

            const summaryData = {summary_json};
            const featureLabels = {labels_json};
            const pumpPredictivity = {pump_json};
            const dumpPredictivity = {dump_json};
            const predictionData = {preds_json};

            // Render Summary Table
            const summaryBody = document.getElementById('summaryBody');
            summaryData.forEach(item => {{
                if (item.Rows > 0) {{
                    const row = document.createElement('tr');
                    const detailLink = `${{item.Symbol}}_correlation_report.html`;
                    row.innerHTML = `
                        <td><span class="symbol-badge" onclick="showTemplate('${{item.Symbol}}')">${{item.Symbol}}</span></td>
                        <td>${{item.Rows.toLocaleString()}}</td>
                        <td class="pump-val">${{item.Pumps}}</td>
                        <td class="dump-val">${{item.Dumps}}</td>
                        <td>${{item['Pump%']}}</td>
                        <td><a href="${{detailLink}}" style="color: var(--accent-primary); text-decoration: none; font-size: 0.8rem; font-weight: bold; border: 1px solid var(--glass-border); padding: 4px 8px; border-radius: 4px; display: inline-flex; align-items: center; gap: 4px;">CHART ↗</a></td>
                    `;
                    summaryBody.appendChild(row);
                }}
            }});

            const commonOptions = {{
                indexAxis: 'y',
                responsive: true,
                maintainAspectRatio: false,
                scales: {{
                    x: {{
                        grid: {{ color: 'rgba(255, 255, 255, 0.05)' }},
                        ticks: {{ color: '#a0a0a0' }}
                    }},
                    y: {{
                        grid: {{ display: false }},
                        ticks: {{ color: '#e0e0e0', font: {{ weight: 'bold' }} }}
                    }}
                }},
                plugins: {{
                    legend: {{ display: false }},
                    tooltip: {{
                        backgroundColor: 'rgba(10, 15, 25, 0.9)',
                        titleFont: {{ size: 14 }},
                        cornerRadius: 8
                    }}
                }}
            }};

            // Render Pump Chart
            new Chart(document.getElementById('pumpChart'), {{
                type: 'bar',
                data: {{
                    labels: featureLabels,
                    datasets: [{{
                        data: pumpPredictivity,
                        backgroundColor: 'rgba(0, 255, 149, 0.4)',
                        borderColor: '#00ff95',
                        borderWidth: 2,
                        borderRadius: 6
                    }}]
                }},
                options: commonOptions
            }});

            // Render Dump Chart
            new Chart(document.getElementById('dumpChart'), {{
                type: 'bar',
                data: {{
                    labels: featureLabels,
                    datasets: [{{
                        data: dumpPredictivity,
                        backgroundColor: 'rgba(255, 77, 77, 0.4)',
                        borderColor: '#ff4d4d',
                        borderWidth: 2,
                        borderRadius: 6
                    }}]
                }},
                options: commonOptions
            }});

            // Render Prediction Chart
            if (predictionData) {{
                document.getElementById('prediction-section').style.display = 'block';
                const ctx = document.getElementById('predictionChart').getContext('2d');
                new Chart(ctx, {{
                    type: 'line',
                    data: {{
                        labels: predictionData.times,
                        datasets: [
                            {{
                                label: 'Price',
                                data: predictionData.prices,
                                borderColor: 'rgba(255, 255, 255, 0.5)',
                                borderWidth: 1,
                                pointRadius: 0,
                                yAxisID: 'yPrice'
                            }},
                            {{
                                label: 'Pump Prob',
                                data: predictionData.pumps,
                                borderColor: '#00ff95',
                                backgroundColor: 'rgba(0, 255, 149, 0.1)',
                                fill: true,
                                tension: 0.4,
                                pointRadius: 0,
                                yAxisID: 'yProb'
                            }},
                            {{
                                label: 'Dump Prob',
                                data: predictionData.dumps,
                                borderColor: '#ff4d4d',
                                backgroundColor: 'rgba(255, 77, 77, 0.1)',
                                fill: true,
                                tension: 0.4,
                                pointRadius: 0,
                                yAxisID: 'yProb'
                            }},
                            {{
                                label: 'Actual Pump Pattern',
                                data: predictionData.target_pumps,
                                borderColor: '#00ff95',
                                backgroundColor: '#00ff95',
                                pointStyle: 'triangle',
                                pointRadius: 8,
                                showLine: false,
                                yAxisID: 'yPrice'
                            }},
                            {{
                                label: 'Actual Dump Pattern',
                                data: predictionData.target_dumps,
                                borderColor: '#ff4d4d',
                                backgroundColor: '#ff4d4d',
                                pointStyle: 'triangle',
                                pointRadius: 8,
                                rotation: 180,
                                showLine: false,
                                yAxisID: 'yPrice'
                            }}
                        ]
                    }},
                    options: {{
                        responsive: true,
                        maintainAspectRatio: false,
                        interaction: {{ mode: 'index', intersect: false }},
                        scales: {{
                            yPrice: {{
                                type: 'linear',
                                display: true,
                                position: 'left',
                                grid: {{ color: 'rgba(255, 255, 255, 0.05)' }},
                                ticks: {{ color: '#a0a0a0' }}
                            }},
                            yProb: {{
                                type: 'linear',
                                display: true,
                                position: 'right',
                                min: 0,
                                max: 1.1,
                                grid: {{ display: false }},
                                ticks: {{ color: '#e0e0e0' }}
                            }},
                            x: {{
                                ticks: {{ color: '#a0a0a0', maxRotation: 0, autoSkip: true, maxTicksLimit: 10 }}
                            }}
                        }},
                        plugins: {{
                            legend: {{
                                labels: {{ color: '#e0e0e0', font: {{ family: 'Inter', weight: '600' }} }},
                                position: 'top'
                            }}
                        }}
                    }}
                }});
            }}
        }});

        // Modal Logic (Outside DOMContentLoaded to be accessible by onclick)
        const modal = document.getElementById('templateModal');
        const closeModal = document.getElementById('closeModal');

        window.onclick = function(event) {{
            if (event.target == modal) {{
                modal.style.display = "none";
            }}
        }}

        if (closeModal) {{
            closeModal.onclick = function() {{
                modal.style.display = "none";
            }}
        }}

        function showTemplate(symbol) {{
            // This needs summaryData which is now local to the listener
            // Re-finding it or making summaryData global
            const summaryData = JSON.parse(document.getElementById('summary_data_json').textContent);
            
            const data = summaryData.find(s => s.Symbol === symbol);
            if (!data || !data.Templates) return;

            document.getElementById('modalSymbolTitle').innerText = symbol + " TEMPLATE";
            renderTemplateList('pumpTemplateList', data.Templates.baseline, data.Templates.pump);
            renderTemplateList('dumpTemplateList', data.Templates.baseline, data.Templates.dump);
            modal.style.display = "block";
        }}

        function renderTemplateList(elementId, baseline, target) {{
            const list = document.getElementById(elementId);
            list.innerHTML = '';
            if (!target) {{
                list.innerHTML = '<p style="color: var(--text-dim); font-style: italic;">No events.</p>';
                return;
            }}
            Object.keys(target).forEach(key => {{
                const targetVal = target[key];
                const baseVal = baseline[key];
                const diff = (Math.abs(baseVal) > 0) ? ((targetVal - baseVal) / Math.abs(baseVal)) * 100 : 0;
                const diffStr = (diff > 0 ? '+' : '') + diff.toFixed(1) + '%';
                const diffClass = diff > 0 ? 'diff-up' : 'diff-down';
                const row = document.createElement('div');
                row.className = 'template-row';
                row.innerHTML = `<span>${{key}}</span><div><span>${{targetVal.toFixed(4)}}</span><span class="${{diffClass}}" style="margin-left: 8px;">${{diffStr}}</span></div>`;
                list.appendChild(row);
            }});
        }}
    </script>
    <!-- Hidden data for global access -->
    <script id="summary_data_json" type="application/json">{summary_json}</script>
</body>
</html>
"""
    
    with open(output_path, "w") as f:
        f.write(html_content)
    
    print(f"HTML Report generated: {output_path}")

if __name__ == "__main__":
    # Mock data for testing
    mock_summary = [
        {"Symbol": "BTCUSDT", "Rows": 2552, "Pumps": 1, "Dumps": 10, "Pump%": "0.0%"}
    ]
    mock_correlation = {
        "target_pump": {"RSI": 0.09, "Liquidity_Imbalance": 0.08},
        "target_dump": {"RSI": -0.02, "Liquidity_Imbalance": -0.06}
    }
    generate_html_report(mock_summary, mock_correlation)
