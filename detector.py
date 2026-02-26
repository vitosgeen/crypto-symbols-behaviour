import pandas as pd
import numpy as np
import xgboost as xgb
import os
import glob
from datetime import datetime

class MarketPatternDetector:
    def __init__(self):
        # Model placeholders as per tech spec
        # Feature list for modeling
        self.feature_cols = [
            'RSI', 'Ratio', 'Wall_Num',
            'Wall_Delta', 'Liquidity_Imbalance', 'Imbalance_Momentum',
            'Volatility_10', 'RSI_Slope', 'Spread_Num', 'Spread_Delta',
            'Vol_Ratio', 'NetProgress_Val', 'NetProgress_Velocity',
            'Ratio_Velocity', 'price_velocity', 'price_acceleration'
        ]
        
        # Store templates for symbols
        self.symbol_templates = {}
        
        # Model placeholders
        self.model_pump = xgb.XGBClassifier(
            max_depth=4, 
            learning_rate=0.05, 
            n_estimators=100,
            objective='binary:logistic'
        )
        self.model_dump = xgb.XGBClassifier(
            max_depth=4, 
            learning_rate=0.05, 
            n_estimators=100,
            objective='binary:logistic'
        )
        
        # Expected column names for parsing
        # Time | Symbol | Side | Price | RSI | Ratio | Clusters | Wall % | PnL | Metric_X ...
        self.columns = [
            'Time', 'Symbol', 'Type', 'Price', 'RSI', 'Ratio', 
            'Clusters', 'Wall_Pct', 'PnL', 'Metric_X', 'Volume', 
            'T_BuySell', 'Spread', 'Drawdown', 'NetProgress', 'Metric_Y'
        ]

    def load_logs(self, symbol_dir):
        """Loads and concatenates all .log files for a given symbol directory."""
        log_files = glob.glob(os.path.join(symbol_dir, "*.log"))
        # Sort by filename which is YYYYMMDD-HH.log, ensuring chronological order
        log_files.sort()
        print(f"Found {len(log_files)} log files.", flush=True)
        
        dfs = []
        for file_path in log_files:
            try:
                print(f"Reading {os.path.basename(file_path)}...", flush=True)
                # Pipe-separated, no header in file based on research
                df = pd.read_csv(file_path, sep='|', names=self.columns, skipinitialspace=True)
                dfs.append(df)
                print(f"  Done. Rows: {len(df)}", flush=True)
            except Exception as e:
                print(f"Error loading {file_path}: {e}")
        
        if not dfs:
            print("No data frames to concatenate.")
            return pd.DataFrame()
            
        full_df = pd.concat(dfs, ignore_index=True)
        # Strip strings only for relevant columns instead of whole dataframe
        str_cols = ['Symbol', 'Type', 'Clusters', 'Wall_Pct']
        for col in str_cols:
            if col in full_df.columns:
                full_df[col] = full_df[col].astype(str).str.strip()
                
        return full_df

    def feature_engineering(self, df):
        """Implements the feature engineering logic from TECH_SPEC."""
        print("Starting feature engineering...")
        # Ensure correct types
        df['Price'] = pd.to_numeric(df['Price'], errors='coerce')
        df['RSI'] = pd.to_numeric(df['RSI'], errors='coerce')
        
        # 1. Parse Complex Strings
        # Clusters: 142B:175A
        df[['Buy_C', 'Sell_C']] = df['Clusters'].astype(str).str.extract(r'(\d+)B:(\d+)A').astype(float)
        
        # Wall %: Strip % and convert to decimal/float
        df['Wall_Num'] = df['Wall_Pct'].astype(str).str.strip().str.replace('%', '', regex=False).astype(float) / 100.0
        
        # 2. Velocity Features (The "Wave" Detectors)
        df['Wall_Delta'] = df['Wall_Num'].diff(3)  # Change over 3 ticks
        df['Liquidity_Imbalance'] = df['Buy_C'] - df['Sell_C']
        df['Imbalance_Momentum'] = df['Liquidity_Imbalance'].rolling(5).mean()
        
        # 3. Consistency Features (The "Trend" Detectors)
        df['Volatility_10'] = df['Price'].rolling(10).std()
        df['RSI_Slope'] = df['RSI'].diff(3)
        
        # 4. New Behavioural Features
        # Spread changes
        df['Spread_Num'] = df['Spread'].astype(str).str.strip().str.rstrip('%').astype(float) / 100.0
        df['Spread_Delta'] = df['Spread_Num'].diff(3)
        
        # Volume Ratio (Buy vs Sell volume from T_BuySell)
        # T_BuySell format: 26308/20809
        df[['Vol_Buy', 'Vol_Sell']] = df['T_BuySell'].astype(str).str.extract(r'(\d+)/(\d+)').astype(float)
        df['Vol_Ratio'] = df['Vol_Buy'] / (df['Vol_Sell'] + 1e-9)
        
        # Net Progress Velocity
        # NetProgress format: -0.007194(0.000095) - extracting the main value
        df['NetProgress_Val'] = df['NetProgress'].astype(str).str.extract(r'([-]?\d+\.\d+)').astype(float)
        df['NetProgress_Velocity'] = df['NetProgress_Val'].diff(3)

        # Ratio velocity
        df['Ratio_Velocity'] = df['Ratio'].diff(3)
        
        # Price derivatives
        df['price_velocity'] = df['Price'].diff(1)
        df['price_acceleration'] = df['price_velocity'].diff(1)

        # Drop rows with NaN values created by diff/rolling
        return df.dropna(subset=['Wall_Delta', 'Volatility_10', 'price_acceleration', 'Vol_Ratio', 'NetProgress_Velocity'])

    def define_targets(self, df):
        """Defines the target variables for training."""
        df = df.copy()  # Avoid SettingWithCopyWarning
        # Shift -10 to look at future price relative to current (longer horizon for "behaviour")
        # Behavior A: Pump (Horizon 10, threshold 0.5%)
        pump_horizon = -10
        pump_threshold = 0.005
        future_return_pump = df['Price'].shift(pump_horizon) / df['Price'] - 1
        df['target_pump'] = (future_return_pump > pump_threshold).astype(int)
        
        # Behavior B: Dump (Horizon 5, threshold -0.5% as per TECH_SPEC)
        dump_horizon = -5
        dump_threshold = -0.005
        future_return_dump = df['Price'].shift(dump_horizon) / df['Price'] - 1
        df['target_dump'] = (future_return_dump < dump_threshold).astype(int)
        
        # Backward compatibility for crash detection
        df['target_crash'] = df['target_dump']
        
        return df.dropna(subset=['target_pump', 'target_dump'])

    def train_models(self, df):
        """Trains both pump and dump models."""
        print("Training models...", flush=True)
        # Ensure only numeric features are used
        X = df[self.feature_cols]
        
        # Train Pump Model
        y_pump = df['target_pump']
        if y_pump.sum() > 0:
            print(f"  Training Pump model ({y_pump.sum()} events)...")
            self.model_pump.fit(X, y_pump)
        else:
            print("  Warning: No pump events found, model might be biased/placeholder.")
            
        # Train Dump Model
        y_dump = df['target_dump']
        if y_dump.sum() > 0:
            print(f"  Training Dump model ({y_dump.sum()} events)...")
            self.model_dump.fit(X, y_dump)
        else:
            print("  Warning: No dump events found, model might be biased/placeholder.")

    def generate_predictions(self, df):
        """Generates probabilities for pump and dump."""
        print("Generating predictions...", flush=True)
        X = df[self.feature_cols]
        
        if hasattr(self.model_pump, "classes_"):
            df['pump_prob'] = self.model_pump.predict_proba(X)[:, 1]
        else:
            df['pump_prob'] = 0.0
            
        if hasattr(self.model_dump, "classes_"):
            df['dump_prob'] = self.model_dump.predict_proba(X)[:, 1]
        else:
            df['dump_prob'] = 0.0
            
        return df

    def analyze_predictivity(self, df):
        """Calculates correlation between features and targets."""
        # List of numeric features we engineered
        # Filter features that exist in the dataframe
        available_features = [f for f in self.feature_cols if f in df.columns]
        
        # Calculate correlations
        correlations = {}
        for target in ['target_pump', 'target_dump']:
            corrs = df[available_features].corrwith(df[target])
            correlations[target] = corrs
            
        return pd.DataFrame(correlations)

    def get_symbol_templates(self, df):
        """Calculates the 'ideal' feature profile preceding pump/dump events for a specific symbol."""
        # Ensure only numeric features are used
        available_features = [f for f in self.feature_cols if f in df.columns]
        
        # Global means for this symbol (baseline)
        baseline = df[available_features].mean().to_dict()
        
        # Means preceding pumps
        pump_mask = df['target_pump'] == 1
        pump_template = None
        if pump_mask.any():
            pump_template = df.loc[pump_mask, available_features].mean().to_dict()
            
        # Means preceding dumps
        dump_mask = df['target_dump'] == 1
        dump_template = None
        if dump_mask.any():
            dump_template = df.loc[dump_mask, available_features].mean().to_dict()
            
        return {
            'baseline': baseline,
            'pump': pump_template,
            'dump': dump_template
        }

    def check_template_proximity(self, symbol, current_row):
        """
        Compares the current features against the symbol's ideal templates.
        Returns a dictionary with similarity scores for pump and dump.
        """
        if symbol not in self.symbol_templates:
            return {'pump_sim': 0.0, 'dump_sim': 0.0}
            
        templates = self.symbol_templates[symbol]
        results = {'pump_sim': 0.0, 'dump_sim': 0.0}
        
        for t_type in ['pump', 'dump']:
            template = templates.get(t_type)
            if not template:
                continue
                
            # Calculate similarity based on features that exist in both
            matches = 0
            total_checked = 0
            
            for feat, target_val in template.items():
                if feat in current_row:
                    current_val = current_row[feat]
                    # Simple similarity: how close is the current value to the template value?
                    # We use a relative difference. If within 20% of the range (approximated by baseline), it's a "good" match.
                    baseline_val = templates['baseline'].get(feat, target_val)
                    denom = abs(target_val - baseline_val) + 1e-9
                    diff = abs(current_val - target_val)
                    
                    # If diff is smaller than 30% of the 'distance' from baseline to template, we call it a match
                    if diff < (denom * 0.5): # 0.5 is a heuristic "near-by" threshold
                        matches += 1
                    total_checked += 1
            
            if total_checked > 0:
                results[f'{t_type}_sim'] = matches / total_checked
                
        return results

    def predict_latest(self, df, symbol=None):
        """Processes the tail of data and returns prediction for the last row."""
        if len(df) < 15: # Need enough for rolling(10) and diff(3)
            return None
            
        processed = self.feature_engineering(df.copy())
        if processed.empty:
            return None
            
        preds = self.generate_predictions(processed)
        latest_row = preds.iloc[-1].to_dict()
        
        # Add template similarity if symbol is provided
        if symbol:
            sims = self.check_template_proximity(symbol, latest_row)
            latest_row.update(sims)
            
        return latest_row

if __name__ == "__main__":
    # Quick test harness
    detector = MarketPatternDetector()
    # Using a known directory from research
    test_dir = "/home/vitos/Projects/vibe_coding/python/crypto-symbols-behaviour/logs/BTCUSDT"
    
    print(f"Loading logs from {test_dir}...", flush=True)
    raw_df = detector.load_logs(test_dir)
    print(f"Raw data shape: {raw_df.shape}", flush=True)
    
    if not raw_df.empty:
        processed_df = detector.feature_engineering(raw_df)
        print(f"Processed data shape: {processed_df.shape}", flush=True)
        
        final_df = detector.define_targets(processed_df)
        print(f"Final data shape with targets: {final_df.shape}", flush=True)
        
        print("\nFeatures overview:", flush=True)
        print(final_df[['Time', 'Price', 'Vol_Ratio', 'Spread_Delta', 'target_pump', 'target_dump']].head(), flush=True)
