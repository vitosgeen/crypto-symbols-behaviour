import sys
import os
import threading
import time
import glob
import pandas as pd
import logging
from datetime import datetime
from dotenv import load_dotenv

# Setup monitor-specific logging
logging.basicConfig(
    filename='tpa_monitor.log',
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    force=True
)
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QPushButton, QLineEdit, QLabel, 
                             QFileDialog, QTextEdit, QProgressBar, QTabWidget,
                             QSpinBox, QFrame, QTableWidget, QTableWidgetItem, QHeaderView)
from PySide6.QtCore import Qt, Signal, QObject, QUrl
from PySide6.QtGui import QFont, QColor, QPalette
from PySide6.QtWebEngineWidgets import QWebEngineView

from detector import MarketPatternDetector
from report_generator import generate_html_report

class WorkerSignals(QObject):
    log = Signal(str)
    progress = Signal(int)
    finished = Signal(object)
    error = Signal(str)
    beep = Signal()
    alert = Signal(str, str, float) # symbol, type, prob
    monitored = Signal(str, int, str, float, float, float, float) # symbol, new_rows, conclusion, p_prob, d_prob, p_sim, d_sim

class TPAGUI(QMainWindow):
    def __init__(self):
        super().__init__()
        self.detector = MarketPatternDetector()
        self.is_monitoring = False
        self.monitor_thread = None
        self.last_row_counts = {}
        
        # Load environment variables
        load_dotenv()
        self.env_logs_dir = os.getenv("LOGS_DIR", "logs")
        self.env_interval = int(os.getenv("CHECK_INTERVAL", "10"))
        
        self.init_ui()
        
    def init_ui(self):
        self.setWindowTitle("TPA - TradeLog Pattern Analyzer")
        self.setMinimumSize(1000, 800)
        
        # Dark Theme Palette
        palette = QPalette()
        palette.setColor(QPalette.Window, QColor(10, 12, 16))
        palette.setColor(QPalette.WindowText, Qt.white)
        palette.setColor(QPalette.Base, QColor(18, 20, 24))
        palette.setColor(QPalette.AlternateBase, QColor(25, 25, 30))
        palette.setColor(QPalette.ToolTipBase, Qt.white)
        palette.setColor(QPalette.ToolTipText, Qt.white)
        palette.setColor(QPalette.Text, Qt.white)
        palette.setColor(QPalette.Button, QColor(35, 37, 42))
        palette.setColor(QPalette.ButtonText, Qt.white)
        palette.setColor(QPalette.Link, QColor(0, 242, 255))
        palette.setColor(QPalette.Highlight, QColor(0, 242, 255))
        palette.setColor(QPalette.HighlightedText, Qt.black)
        self.setPalette(palette)
        
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setSpacing(10)
        main_layout.setContentsMargins(20, 20, 20, 20)
        
        # Header
        header_container = QWidget()
        header_layout = QVBoxLayout(header_container)
        header_layout.setContentsMargins(0, 0, 0, 10)
        
        title_label = QLabel("TPA INTELLIGENCE")
        title_font = QFont("Outfit", 28, QFont.Bold)
        title_label.setFont(title_font)
        title_label.setStyleSheet("color: #00f2ff; letter-spacing: 2px;")
        
        subtitle_label = QLabel("Crypto Behaviour & Correlation Analyzer")
        subtitle_font = QFont("Inter", 10)
        subtitle_label.setFont(subtitle_font)
        subtitle_label.setStyleSheet("color: #707070; text-transform: uppercase; font-weight: 600;")
        
        header_layout.addWidget(title_label)
        header_layout.addWidget(subtitle_label)
        main_layout.addWidget(header_container)

        # Tabs
        self.tabs = QTabWidget()
        self.tabs.setStyleSheet("""
            QTabWidget::pane { border: 1px solid #25272c; background: #0a0c10; border-radius: 8px; margin-top: -1px; }
            QTabBar::tab { background: #15171c; color: #707070; padding: 12px 30px; border-top-left-radius: 8px; border-top-right-radius: 8px; font-weight: bold; margin-right: 2px; }
            QTabBar::tab:selected { background: #25272c; color: #00f2ff; border-bottom: 2px solid #00f2ff; }
            QTabBar::tab:hover { background: #1e2025; }
        """)
        
        # TAB 1: FULL ANALYSIS
        analysis_tab = QWidget()
        analysis_layout = QVBoxLayout(analysis_tab)
        analysis_layout.setSpacing(20)
        analysis_layout.setContentsMargins(20, 20, 20, 20)
        
        # Directory Selection Group
        dir_group = QWidget()
        dir_group.setStyleSheet("background: #15171c; border-radius: 12px; border: 1px solid #25272c;")
        dir_group_layout = QVBoxLayout(dir_group)
        dir_group_layout.setContentsMargins(20, 20, 20, 20)
        
        dir_label = QLabel("LOGS DIRECTORY")
        dir_label.setStyleSheet("color: #a0a0a0; font-weight: bold; border: none; font-size: 10px;")
        dir_group_layout.addWidget(dir_label)
        
        dir_input_layout = QHBoxLayout()
        self.dir_input = QLineEdit()
        self.dir_input.setText(os.path.abspath(self.env_logs_dir))
        self.dir_input.setStyleSheet("padding: 12px; background: #0d0f12; border-radius: 6px; border: 1px solid #1e2025; color: #e0e0e0;")
        
        browse_btn = QPushButton("CHOOSE")
        browse_btn.setFixedWidth(100)
        browse_btn.setStyleSheet("padding: 12px; background: #25272c; border-radius: 6px; font-weight: bold; color: #00f2ff; border: 1px solid #35373c;")
        browse_btn.clicked.connect(self.browse_dir)
        
        dir_input_layout.addWidget(self.dir_input)
        dir_input_layout.addWidget(browse_btn)
        dir_group_layout.addLayout(dir_input_layout)
        analysis_layout.addWidget(dir_group)
        
        self.analyze_btn = QPushButton("START FULL MODEL TRAINING & ANALYSIS")
        self.analyze_btn.setMinimumHeight(60)
        self.analyze_btn.setStyleSheet("""
            QPushButton { background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #00f2ff, stop:1 #7000ff); border-radius: 12px; color: white; font-weight: 800; font-size: 14px; }
            QPushButton:hover { background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #00d2ff, stop:1 #6000ff); }
            QPushButton:disabled { background: #25272c; color: #555; }
        """)
        self.analyze_btn.clicked.connect(self.start_analysis)
        analysis_layout.addWidget(self.analyze_btn)
        
        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedHeight(8)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setStyleSheet("QProgressBar { background-color: #0d0f12; border: none; border-radius: 4px; } QProgressBar::chunk { background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #00f2ff, stop:1 #7000ff); border-radius: 4px; }")
        self.progress_bar.setVisible(False)
        analysis_layout.addWidget(self.progress_bar)
        
        self.log_output = QTextEdit()
        self.log_output.setReadOnly(True)
        self.log_output.setStyleSheet("background: #0d0f12; border: 1px solid #1e2025; border-radius: 12px; color: #a0a0a0; font-family: 'JetBrains Mono'; font-size: 12px; padding: 15px;")
        analysis_layout.addWidget(self.log_output)
        
        self.tabs.addTab(analysis_tab, "HISTORICAL ANALYSIS")
        
        # TAB 2: LIVE MONITORING
        monitor_tab = QWidget()
        monitor_layout = QVBoxLayout(monitor_tab)
        monitor_layout.setSpacing(20)
        monitor_layout.setContentsMargins(20, 20, 20, 20)
        
        # Monitor Config
        config_group = QWidget()
        config_group.setStyleSheet("background: #15171c; border-radius: 12px; border: 1px solid #25272c;")
        config_layout = QHBoxLayout(config_group)
        config_layout.setContentsMargins(20, 20, 20, 20)
        
        interval_layout = QVBoxLayout()
        interval_label = QLabel("CHECK INTERVAL (SECONDS)")
        interval_label.setStyleSheet("color: #a0a0a0; font-weight: bold; font-size: 10px;")
        self.interval_input = QSpinBox()
        self.interval_input.setRange(1, 560)
        self.interval_input.setValue(self.env_interval)
        self.interval_input.setStyleSheet("padding: 12px; background: #0d0f12; border-radius: 6px; border: 1px solid #1e2025; color: #00f2ff; font-weight: bold; min-width: 150px;")
        interval_layout.addWidget(interval_label)
        interval_layout.addWidget(self.interval_input)
        
        self.monitor_btn = QPushButton("START LIVE MONITORING")
        self.monitor_btn.setMinimumHeight(55)
        self.monitor_btn.setMinimumWidth(250)
        self.monitor_btn.setStyleSheet("""
            QPushButton { background: #25272c; border-radius: 10px; color: #00f2ff; font-weight: 800; border: 1px solid #00f2ff; }
            QPushButton:hover { background: #1e2025; }
        """)
        self.monitor_btn.clicked.connect(self.toggle_monitoring)
        
        config_layout.addLayout(interval_layout)
        config_layout.addStretch()
        config_layout.addWidget(self.monitor_btn)
        monitor_layout.addWidget(config_group)
        
        # Monitor Activity Feed (Table)
        feed_label = QLabel("LIVE MONITORING ACTIVITY")
        feed_label.setStyleSheet("color: #707070; font-weight: bold; font-size: 10px;")
        monitor_layout.addWidget(feed_label)
        
        self.monitor_table = QTableWidget()
        self.monitor_table.setColumnCount(6)
        self.monitor_table.setHorizontalHeaderLabels(["TIME", "SYMBOL", "NEW ROWS", "CONCLUSION", "CONFIDENCE", "NEAR TEMPLATE"])
        self.monitor_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.monitor_table.setStyleSheet("""
            QTableWidget { background: #0d0f12; border: 1px solid #1e2025; border-radius: 12px; gridline-color: #1e2025; color: #a0a0a0; }
            QHeaderView::section { background: #15171c; color: #707070; padding: 10px; border: none; font-weight: bold; font-size: 10px; }
            QTableWidget::item { padding: 10px; border-bottom: 1px solid #101216; }
        """)
        self.monitor_table.verticalHeader().setVisible(False)
        self.monitor_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.monitor_table.setEditTriggers(QTableWidget.NoEditTriggers)
        monitor_layout.addWidget(self.monitor_table)
        
        # Keep a small alert history at the bottom
        alert_label = QLabel("RECENT HIGH-PROBABILITY ALERTS")
        alert_label.setStyleSheet("color: #707070; font-weight: bold; font-size: 10px; margin-top: 10px;")
        monitor_layout.addWidget(alert_label)
        
        self.alert_output = QTextEdit()
        self.alert_output.setReadOnly(True)
        self.alert_output.setFixedHeight(120)
        self.alert_output.setStyleSheet("background: #0d0f12; border: 1px solid #1e2025; border-radius: 12px; color: #00ff95; font-family: 'JetBrains Mono'; font-size: 12px; padding: 10px;")
        monitor_layout.addWidget(self.alert_output)
        
        self.tabs.addTab(monitor_tab, "LIVE MONITORING")

        # TAB 3: REPORT
        self.report_tab = QWidget()
        report_layout = QVBoxLayout(self.report_tab)
        report_layout.setContentsMargins(0, 0, 0, 0)
        
        # Tools bar for report
        report_tools = QWidget()
        report_tools.setStyleSheet("background: #15171c; border-bottom: 1px solid #25272c;")
        report_tools_layout = QHBoxLayout(report_tools)
        report_tools_layout.setContentsMargins(10, 5, 10, 5)
        
        self.report_label = QLabel("ANALYSIS REPORT")
        self.report_label.setStyleSheet("color: #707070; font-weight: bold; font-size: 10px;")
        
        self.open_external_btn = QPushButton("OPEN IN BROWSER")
        self.open_external_btn.setFixedWidth(150)
        self.open_external_btn.setStyleSheet("""
            QPushButton { background: #1e2025; border: 1px solid #35373c; border-radius: 4px; color: #a0a0a0; font-size: 11px; font-weight: bold; padding: 5px; }
            QPushButton:hover { background: #25272c; color: #00f2ff; }
        """)
        self.open_external_btn.clicked.connect(self.open_report_externally)
        
        report_tools_layout.addWidget(self.report_label)
        report_tools_layout.addStretch()
        report_tools_layout.addWidget(self.open_external_btn)
        
        report_layout.addWidget(report_tools)
        
        self.web_view = QWebEngineView()
        # Set a dark background before loading content
        self.web_view.setStyleSheet("background-color: #0a0c10;")
        report_layout.addWidget(self.web_view)
        
        self.tabs.addTab(self.report_tab, "REPORT")

        main_layout.addWidget(self.tabs)
        
        # Status Bar
        self.status_label = QLabel("READY")
        self.status_label.setStyleSheet("color: #404040; font-weight: bold; font-size: 11px;")
        main_layout.addWidget(self.status_label, 0, Qt.AlignCenter)
        
        # Signals Setup
        self.signals = WorkerSignals()
        self.signals.log.connect(self.write_log)
        self.signals.progress.connect(self.update_progress)
        self.signals.finished.connect(self.on_finished)
        self.signals.error.connect(self.on_error)
        self.signals.beep.connect(self.play_beep)
        self.signals.alert.connect(self.on_alert)
        self.signals.monitored.connect(self.on_monitored_check)

        # Load existing report if available
        self.current_report = "all_symbols_correlation_report.html"
        if os.path.exists(self.current_report):
            abs_path = os.path.abspath(self.current_report)
            self.web_view.setUrl(QUrl.fromLocalFile(abs_path))

    def browse_dir(self):
        directory = QFileDialog.getExistingDirectory(self, "Select Logs Directory", self.dir_input.text())
        if directory:
            self.dir_input.setText(directory)

    def write_log(self, text):
        self.log_output.append(text)
        # Auto scroll to bottom
        self.log_output.verticalScrollBar().setValue(self.log_output.verticalScrollBar().maximum())
        
    def update_progress(self, val):
        self.progress_bar.setValue(val)
        
    def play_beep(self):
        # Using QApplication.beep() which is cross-platform
        QApplication.beep()

    def toggle_monitoring(self):
        if not self.is_monitoring:
            self.start_monitoring()
        else:
            self.stop_monitoring()

    def start_monitoring(self):
        logs_dir = self.dir_input.text()
        if not os.path.exists(logs_dir):
            self.on_error("Logs directory not found.")
            return

        # Check if models are trained
        if not hasattr(self.detector.model_pump, "classes_") or not hasattr(self.detector.model_dump, "classes_"):
            self.write_log("<span style='color: #ffa500;'>[WARNING] Models are not trained yet. Please run 'HISTORICAL ANALYSIS' first to train predictive models, otherwise monitoring will not produce predictions.</span>")
            self.tabs.setCurrentIndex(0) # Switch back to training tab
            return

        self.is_monitoring = True
        self.monitor_btn.setText("STOP LIVE MONITORING")
        self.monitor_btn.setStyleSheet("""
            QPushButton { background: #ff4d4d; border-radius: 10px; color: white; font-weight: 800; }
        """)
        
        interval = self.interval_input.value()
        self.monitor_thread = threading.Thread(target=self.run_monitoring_task, args=(logs_dir, interval))
        self.monitor_thread.daemon = True
        self.monitor_thread.start()
        self.status_label.setText("MONITORING ACTIVE")
        self.status_label.setStyleSheet("color: #00ff95;")
        
    def stop_monitoring(self):
        self.is_monitoring = False
        self.monitor_btn.setText("START LIVE MONITORING")
        self.monitor_btn.setStyleSheet("""
            QPushButton { background: #25272c; border-radius: 10px; color: #00f2ff; font-weight: 800; border: 1px solid #00f2ff; }
        """)
        self.status_label.setText("MONITORING STOPPED")
        self.status_label.setStyleSheet("color: #404040;")

    def run_monitoring_task(self, logs_dir, interval):
        self.signals.log.emit(f"<span style='color: #00f2ff;'>[MONITOR] Starting live check (Interval: {interval}s)...</span>")
        
        while self.is_monitoring:
            try:
                # Detect if this is a root log dir (contains subdirs) or a single symbol dir
                items = os.listdir(logs_dir)
                symbols = [d for d in items if os.path.isdir(os.path.join(logs_dir, d))]
                
                if not symbols and any(f.endswith('.log') for f in items):
                    # Single symbol directory
                    symbol_self = os.path.basename(logs_dir.rstrip(os.sep))
                    symbols_to_process = [(symbol_self, logs_dir)]
                    logging.info(f"Targeting single symbol directory: {symbol_self}")
                    self.signals.log.emit(f"<span style='color: #ffa500;'>[MONITOR] Targeting single symbol: {symbol_self}</span>")
                else:
                    # Filter symbols based on .env SYMBOLS if not context 'ALL'
                    env_symbols = os.getenv("SYMBOLS", "ALL")
                    if env_symbols != "ALL":
                        allowed = [s.strip() for s in env_symbols.split(",")]
                        symbols = [s for s in symbols if s in allowed]
                        logging.info(f"Filtered to {len(symbols)} symbols based on SYMBOLS env")
                    
                    symbols_to_process = [(s, os.path.join(logs_dir, s)) for s in symbols]
                    logging.info(f"Scanning root directory, found {len(symbols)} symbols to process")
                    # Feedback to user so they know it's not "stuck"
                    self.signals.log.emit(f"<span style='color: #707070;'>[MONITOR] Scanning {len(symbols)} symbols...</span>")

                for symbol, symbol_dir in symbols_to_process:
                    if not self.is_monitoring: break
                    
                    logging.info(f"Checking {symbol} in {symbol_dir}")
                    log_files = glob.glob(os.path.join(symbol_dir, "*.log"))
                    if not log_files: 
                        logging.warning(f"No .log files found in {symbol_dir}")
                        continue
                    log_files.sort()
                    latest_file = log_files[-1]
                    logging.info(f"Latest log: {os.path.basename(latest_file)}")
                    
                    try:
                        # Count total rows to find "new rows"
                        with open(latest_file, 'r', encoding='utf-8', errors='ignore') as f:
                            total_rows = sum(1 for _ in f)
                        
                        # Initialize or update last_row_counts
                        # If first time, we say 0 rows are "new" or all are new? 
                        # Let's say 0 are new on the very first check to avoid confusion.
                        if symbol not in self.last_row_counts:
                            self.last_row_counts[symbol] = total_rows
                            new_rows = 0
                        else:
                            new_rows = total_rows - self.last_row_counts[symbol]
                            self.last_row_counts[symbol] = total_rows
                        
                        # Optimized reading of last N lines (much faster for large logs)
                        import subprocess
                        from io import StringIO
                        try:
                            # Read last 50 lines using system tail (very fast)
                            tail_out = subprocess.check_output(['tail', '-n', '50', latest_file]).decode('utf-8', errors='ignore')
                            df = pd.read_csv(StringIO(tail_out), sep='|', names=self.detector.columns, skipinitialspace=True)
                            logging.info(f"Read {len(df)} rows from tail of {os.path.basename(latest_file)}")
                        except Exception as tail_err:
                            logging.warning(f"Tail failed, falling back to full read: {tail_err}")
                            df = pd.read_csv(latest_file, sep='|', names=self.detector.columns, skipinitialspace=True).tail(30)
                        
                        if df.empty:
                            logging.warning(f"DataFrame empty for {symbol}")
                            continue
                        
                        preds = self.detector.predict_latest(df, symbol=symbol)
                        p_prob = 0.0
                        d_prob = 0.0
                        p_sim = preds.get('pump_sim', 0.0) if preds else 0.0
                        d_sim = preds.get('dump_sim', 0.0) if preds else 0.0
                        conclusion = "NEUTRAL"
                        
                        if preds:
                            p_prob = preds.get('pump_prob', 0)
                            d_prob = preds.get('dump_prob', 0)
                            
                            if p_prob > 0.7 or p_sim > 0.8: # React if high probability OR very near template
                                conclusion = "PUMP"
                                if p_prob > 0.7:
                                    self.signals.alert.emit(symbol, "PUMP (MODEL)", p_prob)
                                else:
                                    self.signals.log.emit(f"  <span style='color: #00ff95;'>[TEMPLATE] {symbol} Profile Match: {(p_sim*100):.0f}%</span>")
                                    self.signals.alert.emit(symbol, "PUMP (TEMPLATE)", p_sim)
                                    
                            elif d_prob > 0.7 or d_sim > 0.8:
                                conclusion = "DUMP"
                                if d_prob > 0.7:
                                    self.signals.alert.emit(symbol, "DUMP (MODEL)", d_prob)
                                else:
                                    self.signals.alert.emit(symbol, "DUMP (TEMPLATE)", d_sim)
                        
                        # Emit signal for EVERY check as requested
                        # signature: monitored(str, int, str, float, float, float, float)
                        # We need to update the Signal definition first.
                        self.signals.monitored.emit(symbol, new_rows, conclusion, p_prob, d_prob, p_sim, d_sim)
                        
                    except Exception as e:
                        import traceback
                        logging.error(f"Error processing {symbol}: {str(e)}")
                        logging.error(traceback.format_exc())
                        continue
                
                # Sleep in chunks to allow quick stop
                for _ in range(interval * 10):
                    if not self.is_monitoring: break
                    time.sleep(0.1)
                    
            except Exception as e:
                self.signals.log.emit(f"<span style='color: #ff4d4d;'>[MONITOR ERROR] {str(e)}</span>")
                time.sleep(2)

    def on_alert(self, symbol, alert_type, prob):
        timestamp = time.strftime("%H:%M:%S")
        color = "#00ff95" if alert_type == "PUMP" else "#ff4d4d"
        msg = f"[{timestamp}] <b>{symbol}</b>: <span style='color: {color};'>{alert_type}</span> PREDICTED (Score: {prob:.2f})"
        self.alert_output.append(msg)
        # Auto scroll alert feed
        self.alert_output.verticalScrollBar().setValue(self.alert_output.verticalScrollBar().maximum())
        self.play_beep()

    def on_monitored_check(self, symbol, new_rows, conclusion, p_prob, d_prob, p_sim, d_sim):
        timestamp = time.strftime("%H:%M:%S")
        
        # Insert at top
        self.monitor_table.insertRow(0)
        
        # Time
        self.monitor_table.setItem(0, 0, QTableWidgetItem(timestamp))
        
        # Symbol
        symbol_item = QTableWidgetItem(symbol)
        symbol_item.setForeground(QColor("#00f2ff"))
        self.monitor_table.setItem(0, 1, symbol_item)
        
        # New Rows
        rows_item = QTableWidgetItem(str(new_rows))
        if new_rows > 0:
            rows_item.setForeground(QColor("#00ff95"))
        self.monitor_table.setItem(0, 2, rows_item)
        
        # Conclusion
        conc_item = QTableWidgetItem(conclusion)
        if conclusion == "PUMP":
            conc_item.setForeground(QColor("#00ff95"))
        elif conclusion == "DUMP":
            conc_item.setForeground(QColor("#ff4d4d"))
        self.monitor_table.setItem(0, 3, conc_item)
        
        # Confidence
        max_prob = max(p_prob, d_prob)
        conf_item = QTableWidgetItem(f"{max_prob*100:.1f}%")
        if max_prob > 0.7:
            conf_item.setForeground(QColor("#00f2ff"))
        self.monitor_table.setItem(0, 4, conf_item)

        # Template Match
        max_sim = max(p_sim, d_sim)
        sim_item = QTableWidgetItem(f"{max_sim*100:.0f}% Match")
        if max_sim > 0.8:
            sim_item.setForeground(QColor("#7000ff"))
            sim_item.setFont(QFont("Inter", 10, QFont.Bold))
        self.monitor_table.setItem(0, 5, sim_item)
        
        # Limit rows to 100 to avoid memory issues
        if self.monitor_table.rowCount() > 100:
            self.monitor_table.removeRow(100)

    def start_analysis(self):
        logs_dir = self.dir_input.text()
        if not os.path.exists(logs_dir):
            self.write_log("<span style='color: #ff4d4d;'>[ERROR] Directory not found.</span>")
            return
            
        self.analyze_btn.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.log_output.clear()
        self.status_label.setText("ANALYZING...")
        self.status_label.setStyleSheet("color: #00f2ff;")
        
        # Initial beep as requested: "give me signal at first"
        self.play_beep()
        self.write_log("<span style='color: #00f2ff;'>[SYSTEM] Starting multi-symbol market behaviour analysis...</span>")
        
        thread = threading.Thread(target=self.run_analysis_task, args=(logs_dir,))
        thread.daemon = True
        thread.start()

    def run_analysis_task(self, logs_dir):
        import traceback
        try:
            symbols = [d for d in os.listdir(logs_dir) if os.path.isdir(os.path.join(logs_dir, d))]
            symbols.sort()
            
            if not symbols:
                self.signals.error.emit("No symbol directories found in logs folder.")
                return

            self.signals.log.emit(f"[INFO] Found {len(symbols)} symbols. Preparing engines...")
            
            results = []
            all_dfs = []
            
            for i, symbol in enumerate(symbols):
                symbol_dir = os.path.join(logs_dir, symbol)
                self.signals.log.emit(f"Processing <b>{symbol}</b>...")
                
                df = self.detector.load_logs(symbol_dir)
                if df.empty or len(df) < 50:
                    self.signals.log.emit(f"  <span style='color: #555;'>Skipped (Insufficient raw rows: {len(df)})</span>")
                    continue
                    
                df = self.detector.feature_engineering(df)
                df = self.detector.define_targets(df)
                
                if df.empty:
                    self.signals.log.emit(f"  <span style='color: #555;'>Skipped (No rows left after processing)</span>")
                    continue

                pumps = int(df['target_pump'].sum())
                dumps = int(df['target_dump'].sum())
                
                templates = self.detector.get_symbol_templates(df)
                results.append({
                    'Symbol': symbol,
                    'Rows': len(df),
                    'Pumps': pumps,
                    'Dumps': dumps,
                    'TotalEvents': pumps + dumps,
                    'Pump%': f"{(pumps / len(df) * 100):.1f}%",
                    'Templates': templates
                })
                
                # Internal store for live monitoring
                self.detector.symbol_templates[symbol] = templates
                
                all_dfs.append(df)
                
                # Generate individual report for this symbol
                self.detector.train_models(df)
                df_preds = self.detector.generate_predictions(df)
                symbol_corr = self.detector.analyze_predictivity(df_preds).to_dict()
                symbol_report_path = os.path.join("dist", f"{symbol}_correlation_report.html")
                os.makedirs("dist", exist_ok=True)
                symbol_pred_data = df_preds[['Time', 'Price', 'pump_prob', 'dump_prob', 'target_pump', 'target_dump']].to_dict(orient='records')
                generate_html_report([results[-1]], symbol_corr, symbol_report_path, prediction_data=symbol_pred_data)
                
                progress = int((i + 1) / len(symbols) * 100)
                self.signals.progress.emit(progress)
                self.signals.log.emit(f"  Done. <span style='color: #00ff95;'>Pumps: {pumps}</span> | <span style='color: #ff4d4d;'>Dumps: {dumps}</span>")

            if all_dfs:
                self.signals.log.emit("\n[TRAINING] Consolidating data and training global predictive models...")
                combined_df = pd.concat(all_dfs, ignore_index=True)
                self.detector.train_models(combined_df)
                
                self.signals.log.emit("[ANALYSIS] Running global correlation matrix...")
                pred_df = self.detector.analyze_predictivity(combined_df)
                correlation_dict = pred_df.to_dict()
                
                report_name = "all_symbols_correlation_report.html"
                generate_html_report(results, correlation_dict, report_name)
                self.signals.finished.emit(report_name)
            else:
                self.signals.error.emit("No symbols provided sufficient data for analysis.")
                
        except Exception as e:
            error_details = traceback.format_exc()
            print(error_details)  # Log to terminal/stderr which PyInstaller can capture
            self.signals.error.emit(f"{str(e)}\n\nCheck console for details if running from terminal.")

    def on_finished(self, report_path):
        self.current_report = report_path
        self.analyze_btn.setEnabled(True)
        self.progress_bar.setValue(100)
        self.status_label.setText("COMPLETE")
        self.status_label.setStyleSheet("color: #00ff95;")
        self.write_log(f"\n<span style='color: #00ff95;'><b>[COMPLETE]</b> Analysis finished successfully.</span>")
        self.write_log(f"<span style='color: #00f2ff;'>Report: {os.path.abspath(report_path)}</span>")
        
        # Signal again on completion
        self.play_beep()
        
        # Load into web view and switch tab
        try:
            abs_path = os.path.abspath(report_path)
            self.web_view.setUrl(QUrl.fromLocalFile(abs_path))
            # Wait a tiny bit then switch tab
            self.tabs.setCurrentWidget(self.report_tab)
        except Exception as e:
            self.write_log(f"<span style='color: #ff4d4d;'>[ERROR] Failed to load report in-app: {str(e)}</span>")
            # Fallback to browser
            self.open_report_externally()
            
    def open_report_externally(self):
        if hasattr(self, 'current_report') and os.path.exists(self.current_report):
            try:
                import webbrowser
                webbrowser.open(os.path.abspath(self.current_report))
            except:
                pass
        else:
            self.write_log("<span style='color: #ffa500;'>[WARNING] No report to open.</span>")

    def on_error(self, message):
        self.analyze_btn.setEnabled(True)
        self.progress_bar.setVisible(False)
        self.status_label.setText("ERROR")
        self.status_label.setStyleSheet("color: #ff4d4d;")
        self.write_log(f"<span style='color: #ff4d4d;'><b>[FATAL ERROR]</b> {message}</span>")

def launch_gui():
    app = QApplication(sys.argv)
    window = TPAGUI()
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    launch_gui()
