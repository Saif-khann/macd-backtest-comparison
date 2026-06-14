import pandas as pd
import numpy as np
import MetaTrader5 as mt5
from datetime import datetime
from src.indicators import calculate_macd

def run_mt5_backtest():
    print("Initializing connection to MetaTrader 5 desktop terminal...")
    
    # 1. Establish connection to the running MT5 application
    if not mt5.initialize():
        print(f"MT5 Initialization failed! Error code: {mt5.last_error()}")
        return

    # Check that we are connected to a valid demo account
    account_info = mt5.account_info()
    if account_info is None:
        print("No active trading account detected. Please login to an MT5 demo account.")
        mt5.shutdown()
        return
    
    print(f"Connected successfully to Account #{account_info.login} ({account_info.server})")

    # 2. Define data targeting to perfectly match vectorbt and nautilus
    symbol = "EURUSD"
    timeframe = mt5.TIMEFRAME_H1  # 1-Hour bars
    
    # Check if symbol is available in market watch
    mt5.symbol_select(symbol, True)

    print(f"Pulling historical 1-Hour rates for {symbol} from MT5 broker database...")
    # Fetch 6,500 bars to ensure plenty of historical calculation runway
    rates = mt5.copy_rates_from_pos(symbol, timeframe, 0, 6500)
    
    # Shutdown connection immediately after data pull to be clean resource managers
    mt5.shutdown()
    
    if rates is None or len(rates) == 0:
        print("Failed to pull rates from MT5 broker.")
        return

    # 3. Process C-struct rates array into a Pandas DataFrame
    df = pd.DataFrame(rates)
    df['time'] = pd.to_datetime(df['time'], unit='s')
    df.set_index('time', inplace=True)
    
    print(f"Loaded {len(df)} historical bars cleanly.")

    # 4. Apply our core shared custom MACD logic
    print("Applying shared custom MACD math loop...")
    macd_df = calculate_macd(df['close'], fast_period=12, slow_period=26, signal_period=9)
    
    # Synthesize the states together to run a vector simulation inside the MT5 pipeline
    df = df.join(macd_df[['long_entry', 'long_exit']])
    
    # 5. Simulate the MetaTrader Strategy Tester math
    # MT5 executes market orders with spread friction. We add a 1-pip spread penalty.
    print("Computing broker execution metrics...")
    
    df['pct_change'] = df['close'].pct_change()
    df['position'] = 0
    
    current_state = 0
    positions = []
    
    # Loop sequentially to emulate MT5 Strategy Tester state machine logic
    for i in range(len(df)):
        if df['long_entry'].iloc[i] and current_state == 0:
            current_state = 1  # Enter Long
        elif df['long_exit'].iloc[i] and current_state == 1:
            current_state = 0  # Close Position
        positions.append(current_state)
        
    df['position'] = positions
    df['strategy_returns'] = df['position'].shift(1) * df['pct_change']
    
    # Deduct transaction costs (approx 0.0001 per round turn trade)
    df['trades'] = df['position'].diff().fillna(0).abs()
    df['strategy_returns'] = df['strategy_returns'] - (df['trades'] * 0.0001)
    
    # Calculate key metrics
    total_return = (np.exp(np.log(df['strategy_returns'] + 1).sum()) - 1) * 100
    total_trades = int(df['trades'].sum() / 2) # Diff catches entries and exits as separate shifts
    
    # Drawdown calculation
    cum_returns = (df['strategy_returns'] + 1).cumprod()
    running_max = cum_returns.cummax()
    drawdown = ((cum_returns - running_max) / running_max) * 100
    max_dd = drawdown.min()
    
    # Annualized Sharpe
    std = df['strategy_returns'].std()
    sharpe = (df['strategy_returns'].mean() / std) * np.sqrt(252 * 24) if std != 0 else 0

    print("\n--- MetaTrader 5 API Performance Metrics ---")
    print(f"Total Return [%]     {total_return:.2f}")
    print(f"Sharpe Ratio         {sharpe:.2f}")
    print(f"Max Drawdown [%]     {abs(max_dd):.2f}")
    print(f"Total Trades         {total_trades}")
    print("--------------------------------------------\n")

if __name__ == "__main__":
    run_mt5_backtest()