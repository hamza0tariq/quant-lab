"""Example adapter for scripts/edge_probe.py. Copy, rename, and wire to the real edge class.
The adapter must call the LIVE code path (feature store + edge.evaluate) with a context rebuilt from recorded bars, using ONLY bars up to now_index."""
PRIMARY_TF = "M15"
HTF_KEYS = ["H4", "D1"]          # data the edge depends on; the probe empties/truncates each to test fail-closed behavior

def _build_store(ctx):
    # Example (replace with the repo's real classes):
    # from backend.core.feature_store import FeatureStore
    # from backend.feeds.base_stream import BarEvent
    # fs = FeatureStore(); 
    # for tf, bars in ctx["bars"].items():
    #     cutoff = ctx["bars"][ctx["primary_tf"]][ctx["now_index"]]["time"]
    #     for b in bars:
    #         if b["time"] <= cutoff: fs.update_bar(BarEvent(symbol=ctx["symbol"], timeframe=tf, bar_time=b["time"], ... gmt_offset_sec=ctx["gmt_offset_sec"]))
    # return fs
    raise NotImplementedError

def evaluate(ctx):
    # fs = _build_store(ctx)
    # edge = EdgeClass(fs)
    # bar = last closed primary bar as BarEvent
    # sig = edge.evaluate(bar)
    # return None if sig is None else {"direction": sig.direction, "entry": sig.entry_price, "sl": sig.stop_loss, "tp": sig.take_profit}
    raise NotImplementedError
