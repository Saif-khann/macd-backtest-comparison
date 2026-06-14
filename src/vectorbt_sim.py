import pandas as pd
import vectorbt as vbt
from src.indicators import calculate_macd

def run_vectorbt_backtest(data_path="data/eurusd_1h.csv"):
    print(f"Loading historical data from {data_path}...")
    
    # 1. Load Data
    # Parse dates and set them as the index so vectorbt understands the timeline
    df = pd.read_csv(data_path, index_col=0, parse_dates=True)
    df = df.sort_index()
    
    # Isolate the Close prices for the strategy
    close_prices = df['Close']
    
    # 2. Generate Signals
    print("Calculating custom MACD signals...")
    macd_df = calculate_macd(close_prices, fast_period=12, slow_period=26, signal_period=9)
    
    # Extract the boolean arrays (True/False) for entries and exits
    entries = macd_df['long_entry']
    exits = macd_df['long_exit']
    
    # 3. Execute Vectorized Backtest
    print("Running vectorbt simulation...")
    
    # vectorbt assumes you reinvest profits. 
    # We add a 0.01% fee to simulate realistic Forex spreads.
    pf = vbt.Portfolio.from_signals(
        close=close_prices,
        entries=entries,
        exits=exits,
        init_cash=10000,
        fees=0.0001,  
        freq='1h'     # Crucial for calculating accurate annualized metrics (like Sharpe)
    )
    
    # 4. Output the Required Metrics
    stats = pf.stats()
    print("\n--- Vectorbt Performance Metrics ---")
    
    # Safely extract the requested metrics from the stats Series
    key_metrics = ['Total Return [%]', 'Sharpe Ratio', 'Max Drawdown [%]', 'Total Trades']
    print(stats[key_metrics].to_string())
    print("------------------------------------\n")
    
    # Optional: If you want to visualize the buy/sell points on a chart, uncomment the line below.
    # pf.plot().show()

if __name__ == "__main__":
    run_vectorbt_backtest()