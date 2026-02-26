# <p align="center">TPA INTELLIGENCE</p>

<p align="center">
  <img src="assets/hero.png" width="800" alt="TPA Intelligence Hero">
</p>

<p align="center">
  <strong>TradeLog Pattern Analyzer</strong> — A high-performance crypto behaviour & correlation engine powered by Gradient Boosting and Advanced Feature Engineering.
</p>

---

## 🚀 Overview

**TPA Intelligence** is a sophisticated market monitoring and pattern recognition system designed to detect high-probability "Pump" and "Dump" events before they occur. By analyzing micro-behaviours in trade logs—such as liquidity imbalances, spread velocity, and volume ratios—TPA builds a predictive model of market movements.

Whether through its **Real-time Monitoring GUI** or its **Batch Analysis CLI**, TPA provides the intelligence needed to understand symbol-specific characteristics and global market trends.

## ✨ Key Features

-   **🧠 Machine Learning Core**: Utilizes **XGBoost** classifiers trained on custom behavioral features to predict market directionality with high precision.
-   **📡 Live Monitoring Engine**: A multi-threaded monitoring system that scans trade logs in real-time, detecting patterns as they form.
-   **📊 Behavioral Templates**: Automatically calculates "Ideal Profiles" for every symbol, comparing current market state against historical winning patterns.
-   **💎 Premium Desktop GUI**: A sleek, dark-themed interface built with **PySide6**, featuring live activity feeds, visual progress tracking, and an integrated report viewer.
-   **📑 Visual HTML Reports**: Generates interactive, Chart.js-powered reports showcasing feature predictivity, correlation matrices, and event timelines.
-   **🔊 Intelligent Alerts**: Real-time auditory and visual alerts when the model detects a high-confidence signal (>70% probability).

## 🛠 Feature Engineering Logic

TPA doesn't just look at price; it looks at the *wave* of the market:

-   **Liquidity Imbalance**: Detects shifts in Order Book clusters (Buy vs Sell walls).
-   **Spread Velocity**: Monitors the rate of change in bid-ask spreads as a proxy for volatility.
-   **NetProgress Velocity**: Analyzes the momentum of successful price advancement.
-   **Behavioral Derivatives**: Calculates Price Velocity and Price Acceleration for early trend detection.

## 📦 Installation

1. **Clone the Repository**
   ```bash
   git clone https://github.com/your-repo/crypto-symbols-behaviour.git
   cd crypto-symbols-behaviour
   ```

2. **Setup Virtual Environment**
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```

3. **Install Dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure Environment**
   Create a `.env` file or use the provided template:
   ```env
   SYMBOLS=BTCUSDT,ETHUSDT,SOLUSDT
   LOGS_DIR=logs
   CHECK_INTERVAL=10
   ```

## 🖥 Usage

### Launch Desktop Intelligence (GUI)
The most intuitive way to use TPA. Includes historical training, live scanning, and report viewing in one window.
```bash
python main.py --gui
```

### Analyst CLI (Terminal)
For power users who want rapid batch processing or headless analysis.

- **Analyze a single symbol and generate a report:**
  ```bash
  python main.py --symbol BTCUSDT --report
  ```

- **Analyze ALL symbols in the logs directory:**
  ```bash
  python main.py --all --report
  ```

## 🏗 Technology Stack

-   **Core**: Python 3.9+
-   **ML**: XGBoost, Scikit-learn, Pandas, NumPy
-   **GUI**: PySide6 (Qt for Python)
-   **Visuals**: Chart.js (via generated HTML reports)
-   **System**: Subprocess-optimized `tail` for high-speed log reading

## ⚖️ Disclaimer

*TPA Intelligence is a tool for behavioral analysis and pattern recognition. It does not constitute financial advice. Market patterns are probabilistic; trade at your own risk.*

---
<p align="center">
  Developed with focus on Deep Market Insights & Technical Excellence.
</p>
