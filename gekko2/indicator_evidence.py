"""Bounded completed-bar indicator evidence, independent of entry and risk rules."""
from decimal import Decimal
from .presets import INDICATOR_PRESETS

D = Decimal
CATALOG = {p.indicator_id:p for p in INDICATOR_PRESETS}
CANDLE_REQUIRED = {"atr", "adx", "stochastic", "supertrend", "ichimoku"}


def mean(values):
    return sum(values) / len(values)


def smooth(values, period, alpha):
    if len(values) < period:
        return []
    value = mean(values[:period])
    result = [value]
    for current in values[period:]:
        value += alpha * (current-value)
        result.append(value)
    return result


def calculate(ident, rows):
    if not rows:
        raise ValueError("No completed bars are available for this timeframe.")
    parameters = CATALOG[ident].default_parameters
    close = [D(r["close"]) for r in rows]
    volume = [D(r["volume"]) for r in rows]
    period = parameters.get("period", parameters.get("k", 20))
    if ident == "vwap":
        raise ValueError("Session VWAP requires intraday prices and volume; daily bars are insufficient.")
    if ident in CANDLE_REQUIRED and any("high" not in r or "low" not in r or "open" not in r for r in rows):
        raise ValueError("Requires complete OHLC candles; close-only prices are never expanded into candles.")
    if ident in ("sma", "ema", "volume_sma", "bollinger"):
        if len(rows) < period:
            raise ValueError(f"Needs {period} completed bars.")
        if ident == "ema":
            return {"value":smooth(close, period, D(2)/D(period+1))[-1]}
        values = volume if ident == "volume_sma" else close
        middle = mean(values[-period:])
        if ident == "bollinger":
            deviation = mean([(v-middle)**2 for v in values[-period:]]).sqrt()*D(parameters["deviation"])
            return {"middle":middle,"upper":middle+deviation,"lower":middle-deviation}
        return {"value":middle}
    if ident == "roc":
        if len(rows) <= period:
            raise ValueError(f"Needs {period+1} completed bars.")
        return {"percent":(close[-1]/close[-period-1]-1)*100}
    if ident == "obv":
        return {"value":sum((volume[i] if close[i]>close[i-1] else -volume[i] if close[i]<close[i-1] else D(0)) for i in range(1,len(rows)))}
    if ident == "rsi":
        if len(rows) <= period:
            raise ValueError(f"Needs {period+1} completed bars.")
        changes = [close[i]-close[i-1] for i in range(1,len(rows))]
        gain = smooth([max(v,D(0)) for v in changes],period,D(1)/period)[-1]
        loss = smooth([max(-v,D(0)) for v in changes],period,D(1)/period)[-1]
        return {"value":100*gain/(gain+loss) if gain+loss else D(0)}
    if ident == "macd":
        fast,slow,signal = parameters["fast"],parameters["slow"],parameters["signal"]
        if len(rows) < slow+signal-1:
            raise ValueError(f"Needs {slow+signal-1} completed bars.")
        short = smooth(close,fast,D(2)/D(fast+1))[slow-fast:]
        long = smooth(close,slow,D(2)/D(slow+1))
        line = [a-b for a,b in zip(short,long)]
        signal_value = smooth(line,signal,D(2)/D(signal+1))[-1]
        return {"macd":line[-1],"signal":signal_value,"histogram":line[-1]-signal_value}
    high,low = [D(r["high"]) for r in rows],[D(r["low"]) for r in rows]
    if ident == "stochastic":
        k,d = parameters["k"],parameters["d"]
        if len(rows) < k+d-1:
            raise ValueError(f"Needs {k+d-1} completed bars.")
        values = []
        for i in range(len(rows)-d,len(rows)):
            upper,lower = max(high[i-k+1:i+1]),min(low[i-k+1:i+1])
            values.append(100*(close[i]-lower)/(upper-lower) if upper!=lower else D(0))
        return {"fast_k":values[-1],"fast_d":mean(values)}
    if ident == "ichimoku":
        if len(rows) < parameters["span"]:
            raise ValueError("Needs 52 completed bars.")
        def midpoint(period):
            return (max(high[-period:])+min(low[-period:]))/2
        conversion,base = midpoint(parameters["conversion"]),midpoint(parameters["base"])
        return {"conversion":conversion,"base":base,"projected_span_a":(conversion+base)/2,
                "projected_span_b":midpoint(parameters["span"]),"projection_sessions":D(parameters["base"])}
    if len(rows) <= period:
        raise ValueError(f"Needs {period+1} completed bars.")
    ranges = [max(high[i]-low[i],abs(high[i]-close[i-1]),abs(low[i]-close[i-1])) for i in range(1,len(rows))]
    atr = smooth(ranges,period,D(1)/period)
    if ident == "atr":
        return {"value":atr[-1]}
    if ident == "adx":
        if len(rows) < period*2:
            raise ValueError(f"Needs {period*2} completed bars.")
        up = [high[i]-high[i-1] for i in range(1,len(rows))]
        down = [low[i-1]-low[i] for i in range(1,len(rows))]
        plus = smooth([a if a>b and a>0 else D(0) for a,b in zip(up,down)],period,D(1)/period)
        minus = smooth([b if b>a and b>0 else D(0) for a,b in zip(up,down)],period,D(1)/period)
        dx = [100*abs(a-b)/(a+b) if a+b else D(0) for a,b in zip(plus,minus)]
        return {"adx":smooth(dx,period,D(1)/period)[-1],
                "plus_di":100*plus[-1]/atr[-1] if atr[-1] else D(0),
                "minus_di":100*minus[-1]/atr[-1] if atr[-1] else D(0)}
    if ident == "supertrend":
        upper,lower,direction = None,None,1
        for i,value in enumerate(atr,start=period):
            middle = (high[i]+low[i])/2
            raw_upper,raw_lower = middle+parameters["multiplier"]*value,middle-parameters["multiplier"]*value
            upper = raw_upper if upper is None or raw_upper<upper or close[i-1]>upper else upper
            lower = raw_lower if lower is None or raw_lower>lower or close[i-1]<lower else lower
            if direction==1 and close[i]<lower:
                direction=-1
            elif direction==-1 and close[i]>upper:
                direction=1
        return {"value":lower if direction==1 else upper,"direction":D(direction)}
    raise ValueError("Unsupported daily indicator.")


def indicator_evidence(rows, selected):
    result = []
    for ident in selected:
        preset = CATALOG[ident]
        item = {"id":ident,"name":preset.name,"parameters":preset.default_parameters,"status":"unavailable","values":{},"reason":""}
        try:
            values = calculate(ident,rows)
            item.update(status="calculated",values={k:format(v,'.8f') for k,v in values.items()})
        except ValueError as exc:
            item["reason"] = str(exc)
        result.append(item)
    return result


def chart_overlays(rows, selected):
    """Price overlays use the research calculator and all saved completed bars.

    Calculate each prefix before the browser selects its visible range. This
    preserves EMA seeding and prevents later bars from changing earlier values.
    Imported history is already limited to 400 daily inputs.
    """
    result = []
    for item in indicator_evidence(rows, [ident for ident in ("sma", "ema") if ident in selected]):
        period = item["parameters"]["period"]
        points = [{"at": rows[end-1]["at"], "value": format(calculate(item["id"], rows[:end])["value"], ".8f")}
                  for end in range(period, len(rows)+1)]
        result.append({key: item[key] for key in ("id", "status", "reason")} |
                      {"period": period, "points": points})
    return result
