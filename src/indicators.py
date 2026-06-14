import pandas as pd
import numpy as np

def calculate_ema(series: pd.Series, period: int) -> pd.Series:
    """
    Calculates the Exponential Moving Average (EMA) manually.
    Formula: EMA_t = (Price_t * alpha) + (EMA_t-1 * (1 - alpha))
    where alpha = 2 / (period + 1)
    """
    # Use pandas ewm with adjust=False to precisely match standard EMA initialization
    return series.ewm(span=period, adjust=False).mean()

def calculate_macd(
    price_series: pd.Series, 
    fast_period: int = 12, 
    slow_period: int = 26, 
    signal_period: int = 9
) -> pd.DataFrame:
    """
    Computes custom MACD Line, Signal Line, and crossover positions.
    """
    df = pd.DataFrame(index=price_series.index)
    df['price'] = price_series
    
    # 1. Calculate Fast and Slow EMAs
    df['fast_ema'] = calculate_ema(price_series, fast_period)
    df['slow_ema'] = calculate_ema(price_series, slow_period)
    
    # 2. Calculate MACD Line (Difference between Fast and Slow EMAs)
    df['macd_line'] = df['fast_ema'] - df['slow_ema']
    
    # 3. Calculate Signal Line (EMA of the MACD Line itself)
    df['signal_line'] = calculate_ema(df['macd_line'], signal_period)
    
    # 4. Generate Crossover Trading Signals
    # Long condition: MACD crosses above Signal Line
    df['prev_macd'] = df['macd_line'].shift(1)
    df['prev_signal'] = df['signal_line'].shift(1)
    
    df['long_entry'] = (df['macd_line'] > df['signal_line']) & (df['prev_macd'] <= df['prev_signal'])
    df['long_exit'] = (df['macd_line'] < df['signal_line']) & (df['prev_macd'] >= df['prev_signal'])
    
    # Convert boolean flags to integer positions (1 = Long, 0 = Flat/Exit)
    df['signal'] = 0
    df.loc[df['long_entry'], 'signal'] = 1
    df.loc[df['long_exit'], 'signal'] = 0
    
    # Clean up temporary calculation columns before returning
    df.drop(columns=['prev_macd', 'prev_signal'], inplace=True)
    
    return df