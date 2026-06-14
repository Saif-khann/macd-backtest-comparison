import pandas as pd
from decimal import Decimal

from nautilus_trader.trading.strategy import Strategy, StrategyConfig
from nautilus_trader.model.data import Bar, BarType
from nautilus_trader.model.enums import OrderSide, PositionSide
from nautilus_trader.model.identifiers import InstrumentId
from nautilus_trader.model.objects import Quantity

# Import the exact same custom math we used in vectorbt
from src.indicators import calculate_macd 

class MACDConfig(StrategyConfig):
    instrument_id: str
    bar_type: str
    trade_size: int = 1000  # 1 Micro-lot
    fast_period: int = 12
    slow_period: int = 26
    signal_period: int = 9

class MACDStrategy(Strategy):
    def __init__(self, config: MACDConfig) -> None:
        super().__init__(config)
        self.instrument_id = InstrumentId.from_str(config.instrument_id)
        # State: store incoming close prices
        self.closes = []
        self.quantity = Quantity.from_int(config.trade_size)

    def on_start(self) -> None:
        # Subscribe to receive bar data events
        real_bar_type = BarType.from_str(self.config.bar_type)
        self.subscribe_bars(real_bar_type)

    def on_bar(self, bar: Bar) -> None:
        # 1. Append the new bar's close price
        self.closes.append(float(bar.close))
        
        # Ensure we have enough data to calculate the MACD + Signal properly
        min_periods = self.config.slow_period + self.config.signal_period + 50 
        if len(self.closes) < min_periods:
            return
            
        # 2. Calculate MACD using our custom logic
        price_series = pd.Series(self.closes)
        macd_df = calculate_macd(
            price_series, 
            self.config.fast_period, 
            self.config.slow_period, 
            self.config.signal_period
        )
        
        # 3. Check the most recent signal generated on this current bar
        current_long_entry = macd_df['long_entry'].iloc[-1]
        current_long_exit = macd_df['long_exit'].iloc[-1]
        
        # 4. Execute Trading Logic
        if current_long_entry:
            # If flat, go long
            if self.portfolio.is_flat(self.instrument_id):
                order = self.order_factory.market(
                    instrument_id=self.instrument_id,
                    order_side=OrderSide.BUY,
                    quantity=self.quantity
                )
                self.submit_order(order)
                
        elif current_long_exit:
            # Exit Long (Go Flat)
            if not self.portfolio.is_flat(self.instrument_id):
                 self.close_all_positions(self.instrument_id)

def run_nautilus_backtest(data_path="data/eurusd_1h.csv"):
    from nautilus_trader.backtest.engine import BacktestEngine, BacktestEngineConfig
    from nautilus_trader.model.data import BarType
    from nautilus_trader.model.identifiers import Venue, Symbol
    from nautilus_trader.model.instruments import CurrencyPair
    from nautilus_trader.model.currencies import USD
    from nautilus_trader.model.objects import Price, Quantity, Money
    from nautilus_trader.model.enums import OmsType, AccountType
    from nautilus_trader.persistence.wranglers import BarDataWrangler
    import pandas as pd
    
    print("Initializing Nautilus Trader Engine...")
    
    # 1. Engine & Venue Setup
    SIM_VENUE = Venue("SIM")
    engine = BacktestEngine(config=BacktestEngineConfig(trader_id="MACD-BACKTESTER"))
    engine.add_venue(
        venue=SIM_VENUE,
        oms_type=OmsType.NETTING, 
        account_type=AccountType.MARGIN,
        base_currency=USD,
        starting_balances=[Money(10000, USD)]
    )
    
    # 2. Define the Instrument Constraints
    eurusd = CurrencyPair(
        InstrumentId(Symbol("EURUSD"), SIM_VENUE), # 1: instrument_id
        Symbol("EURUSD"),                          # 2: raw_symbol
        USD,                                       # 3: base_currency
        USD,                                       # 4: quote_currency
        5,                                         # 5: price_precision
        0,                                         # 6: size_precision
        Price.from_str("0.00001"),                 # 7: price_increment
        Quantity.from_int(1),                      # 8: size_increment
        Quantity.from_int(1),                      # 9: multiplier
        Quantity.from_int(1000)                    # 10: lot_size
    )
    engine.add_instrument(eurusd)
    
    # 3. Wrangle the CSV Data into Nautilus Event Objects
    print("Converting Pandas Data to Event Stream...")
    bar_type = BarType.from_str(f"{eurusd.id}-1-HOUR-LAST-EXTERNAL")
    
    # Load the DataFrame
    df = pd.read_csv(data_path, index_col=0, parse_dates=True)
    df = df.sort_index()
    
    # Construct native Cython Bars manually (Bypassing the broken Wrangler)
    print("Constructing native Bar objects...")
    bars = []
    for ts, row in df.iterrows():
        dt_ns = int(ts.timestamp() * 1_000_000_000)
        bar = Bar(
            bar_type=bar_type,
            open=Price.from_str(f"{row['Open']:.5f}"),
            high=Price.from_str(f"{row['High']:.5f}"),
            low=Price.from_str(f"{row['Low']:.5f}"),
            close=Price.from_str(f"{row['Close']:.5f}"),
            volume=Quantity.from_int(0),
            ts_event=dt_ns,
            ts_init=dt_ns,
        )
        bars.append(bar)
        
    engine.add_data(bars)
    
    # 4. Attach Strategy & Run
    strategy = MACDStrategy(config=MACDConfig(
        instrument_id=str(eurusd.id),
        bar_type=str(bar_type),
    ))
    engine.add_strategy(strategy)
    
    print("Running Event-Driven Simulation...")
    engine.run()
    
    # 5. Output Report
    # Nautilus automatically logs the comprehensive PnL and Returns statistics during teardown.
    print("\nSimulation complete! Refer to the Nautilus Engine logs above for Sharpe, PnL, and Total Trades.")

if __name__ == "__main__":
    run_nautilus_backtest()