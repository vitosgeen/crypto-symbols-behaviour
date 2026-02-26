import argparse
import os
import sys
import pandas as pd
from dotenv import load_dotenv
from detector import MarketPatternDetector
from report_generator import generate_html_report

# Load environment variables
load_dotenv()
def main():
    # Get defaults from .env if available
    env_symbols = os.getenv("SYMBOLS", "BTCUSDT")
    env_logs_dir = os.getenv("LOGS_DIR", "logs")
    
    parser = argparse.ArgumentParser(description="TradeLog Pattern Analyzer (TPA)")
    parser.add_argument("--symbol", type=str, default=env_symbols if env_symbols != "ALL" else "BTCUSDT", help="Symbol to analyze (e.g. BTCUSDT)")
    parser.add_argument("--logs_dir", type=str, default=env_logs_dir, help="Base directory for logs")
    parser.add_argument("--all", action="store_true", default=(env_symbols == "ALL"), help="Analyze all symbols in the logs directory")
    parser.add_argument("--report", action="store_true", help="Generate detailed feature correlation report")
    parser.add_argument("--gui", action="store_true", help="Launch desktop GUI")
    
    # Check if any arguments were provided (other than the script name)
    args_provided = len(sys.argv) > 1
    
    # Priority Fix: If --symbol is explicitly provided in CLI, we should disable the default --all
    # We do a pre-parse check of sys.argv
    cli_args = sys.argv[1:]
    is_symbol_explicit = any(arg.startswith("--symbol") for arg in cli_args)
    is_all_explicit = any(arg.startswith("--all") for arg in cli_args)
    
    args = parser.parse_args()
    
    if is_symbol_explicit and not is_all_explicit:
        args.all = False
    
    if args.gui or not args_provided:
        from gui import launch_gui
        launch_gui()
        return
    
    detector = MarketPatternDetector()
    
    if args.all:
        if env_symbols == "ALL":
            symbols = [d for d in os.listdir(args.logs_dir) if os.path.isdir(os.path.join(args.logs_dir, d))]
        else:
            symbols = [s.strip() for s in env_symbols.split(",")]
        symbols.sort()
        print(f"--- TPA Multi-Symbol Analysis for {len(symbols)} symbols ---")
        
        results = []
        all_dfs = []
        for symbol in symbols:
            symbol_dir = os.path.join(args.logs_dir, symbol)
            print(f"Analyzing {symbol}...", end=" ", flush=True)
            df = detector.load_logs(symbol_dir)
            if df.empty:
                print("No data.")
                continue
            
            if len(df) < 50:
                print(f"Skipping (Insufficient data: {len(df)} rows).")
                continue
            
            try:
                df = detector.feature_engineering(df)
                df = detector.define_targets(df)
                pumps = df['target_pump'].sum()
                dumps = df['target_dump'].sum()
                templates = detector.get_symbol_templates(df)
                results.append({
                    'Symbol': symbol,
                    'Rows': len(df),
                    'Pumps': int(pumps),
                    'Dumps': int(dumps),
                    'TotalEvents': int(pumps + dumps),
                    'Pump%': f"{(pumps / len(df) * 100):.1f}%" if len(df) > 0 else "0%",
                    'Templates': templates
                })
                print(f"Done. Rows: {len(df)}, Pumps: {pumps}, Dumps: {dumps}")
                if args.report:
                    all_dfs.append(df)
                    # Generate individual report in the loop so user can see per-symbol details
                    detector.train_models(df)
                    df = detector.generate_predictions(df)
                    symbol_corr = detector.analyze_predictivity(df).to_dict()
                    symbol_report_path = os.path.join("dist", f"{symbol}_correlation_report.html")
                    symbol_pred_data = df[['Time', 'Price', 'pump_prob', 'dump_prob', 'target_pump', 'target_dump']].to_dict(orient='records')
                    generate_html_report([results[-1]], symbol_corr, symbol_report_path, prediction_data=symbol_pred_data)
            except Exception as e:
                print(f"Error: {e}")
        
        if results:
            print("\n--- Summary Report ---")
            report_df = pd.DataFrame(results)
            print(report_df.to_string(index=False))
            
            if args.report and all_dfs:
                # Train and Predict Global Models
                print("\nTraining global predictive models...")
                combined_df = pd.concat(all_dfs, ignore_index=True)
                detector.train_models(combined_df)
                
                print("\n--- Global Feature Predictivity (All Symbols) ---")
                pred_df = detector.analyze_predictivity(combined_df)
                print(pred_df.sort_values(by='target_pump', ascending=False).to_string())
                
                # Generate HTML Report
                print("\nGenerating HTML Visual Report...")
                correlation_dict = pred_df.to_dict()
                
                # For global report, we don't necessarily show a single timeline of predictions
                # unless we pick a representative symbol, but we can pass the combined data logic.
                report_path = os.path.join("dist", "all_symbols_correlation_report.html")
                os.makedirs("dist", exist_ok=True)
                generate_html_report(results, correlation_dict, report_path)
                print(f"Summary report generated: {report_path}")
                print(f"Individual symbol reports generated in 'dist/' folder.")
                
            print("\nAnalysis complete.")
        return

    # Single symbol logic
    symbol_dir = os.path.join(args.logs_dir, args.symbol)
    if not os.path.exists(symbol_dir):
        print(f"Error: Directory {symbol_dir} not found.")
        return

    print(f"--- TPA Analysis for {args.symbol} ---")
    print(f"Loading logs from {symbol_dir}...")
    df = detector.load_logs(symbol_dir)
    
    if df.empty:
        print("No data found.")
        return
        
    if len(df) < 50:
        print(f"Error: Insufficient data for {args.symbol} ({len(df)} rows). Min 50 required.")
        return
        
    print(f"Processing {len(df)} rows...")
    df = detector.feature_engineering(df)
    df = detector.define_targets(df)
    
    print(f"Processing complete.")
    print(f"Final dataset shape: {df.shape}")
    
    if args.report:
        print("\n--- Feature Predictivity (Correlation) ---")
        pred_df = detector.analyze_predictivity(df)
        print(pred_df.sort_values(by='target_pump', ascending=False).to_string())

    print(f"Pump events detected: {df['target_pump'].sum()} / {len(df)}")
    print(f"Dump events detected: {df['target_dump'].sum()} / {len(df)}")
    
    # Show top pump events if any
    if df['target_pump'].sum() > 0:
        print("\nRecent Pump Events:")
        print(df[df['target_pump'] == 1][['Time', 'Price', 'Vol_Ratio', 'Spread_Delta', 'NetProgress_Velocity']].tail())

    # Show top dump events if any
    if df['target_dump'].sum() > 0:
        print("\nRecent Dump Events:")
        print(df[df['target_dump'] == 1][['Time', 'Price', 'Vol_Ratio', 'Spread_Delta', 'NetProgress_Velocity']].tail())

    # Generate HTML Report for single symbol
    print("\nGenerating HTML Visual Report...")
    
    # Train and Predict for single symbol
    detector.train_models(df)
    df = detector.generate_predictions(df)
    
    pred_df = detector.analyze_predictivity(df)
    correlation_dict = pred_df.to_dict()
    
    summary_data = [{
        'Symbol': args.symbol,
        'Rows': len(df),
        'Pumps': int(df['target_pump'].sum()),
        'Dumps': int(df['target_dump'].sum()),
        'TotalEvents': int(df['target_pump'].sum() + df['target_dump'].sum()),
        'Pump%': f"{(df['target_pump'].sum() / len(df) * 100):.1f}%",
        'Templates': detector.get_symbol_templates(df)
    }]
    
    # Pass prediction data to HTML generator (including ground truth patterns)
    prediction_data = df[['Time', 'Price', 'pump_prob', 'dump_prob', 'target_pump', 'target_dump']].to_dict(orient='records')
    report_path = os.path.join("dist", f"{args.symbol}_correlation_report.html")
    os.makedirs("dist", exist_ok=True)
    generate_html_report(summary_data, correlation_dict, report_path, prediction_data=prediction_data)

if __name__ == "__main__":
    main()
