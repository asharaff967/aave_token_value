"""Meeting charts. Reads processed frames only."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.ticker import FuncFormatter

from .config import CHARTS, FOCUS_CHAINS

SURFACE, INK, INK2, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df"
# Colour follows the chain, never its rank. Order is the validated palette order.
CHAIN_COLOR = {"Ethereum": "#2a78d6", "Arbitrum": "#eb6834", "Base": "#1baf7a",
               "Plasma": "#eda100", "Monad": "#e87ba4", "Other": "#008300"}
LINE_A, LINE_B = "#2a78d6", "#eb6834"

plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "font.family": "DejaVu Sans", "font.size": 10, "text.color": INK,
    "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
    "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRID, "grid.linewidth": 0.8,
    "axes.axisbelow": True, "xtick.major.size": 0, "ytick.major.size": 0,
    "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlelocation": "left",
})

billions = FuncFormatter(lambda v, _: f"${v / 1e9:.0f}B")
percent = FuncFormatter(lambda v, _: f"{v * 100:.0f}%")


def _title(fig, title, subtitle):
    fig.text(0.01, 0.985, title, fontsize=13, fontweight="bold", va="top")
    fig.text(0.01, 0.945, subtitle, fontsize=9.5, color=INK2, va="top")


def _events(axes, events, label_ax=None):
    """Numbered vertical lines on every axis, with a key under the figure."""
    if events is None or events.empty:
        return ""
    lo, hi = mdates.num2date(axes[0].get_xlim()[0]), mdates.num2date(axes[0].get_xlim()[1])
    ev = events[(events["date"] >= pd.Timestamp(lo.date())) & (events["date"] <= pd.Timestamp(hi.date()))].reset_index(drop=True)
    for ax in axes:
        for d in ev["date"]:
            ax.axvline(d, color=INK2, linewidth=0.9, linestyle=(0, (3, 3)), zorder=1)
    top = label_ax or axes[0]
    prev = None
    for i, d in enumerate(ev["date"]):
        # Events a day apart would overprint: nudge the later label to the right.
        close = prev is not None and (d - prev).days < 45
        top.annotate(str(i + 1), xy=(d, 1.0), xycoords=("data", "axes fraction"),
                     xytext=(7 if close else -7, 3), textcoords="offset points",
                     ha="left" if close else "right", va="bottom", fontsize=8.5, color=INK2, fontweight="bold")
        prev = d
    return "Events:  " + "    ".join(f"{i + 1}  {r.event.split(';')[0].split(' (')[0]} ({r.date:%d %b %Y})" for i, r in ev.iterrows())


def _finish(fig, name, key="", note=""):
    y = 0.012
    if note:
        fig.text(0.01, y, note, fontsize=8, color=INK2, va="bottom")
        y += 0.028
    if key:
        fig.text(0.01, y, key, fontsize=8, color=INK2, va="bottom")
    fig.savefig(CHARTS / name, dpi=160)
    plt.close(fig)


def _by_focus_chain(chain_daily, col):
    d = chain_daily.copy()
    d["grp"] = d["chain"].where(d["chain"].isin(FOCUS_CHAINS), "Other")
    w = d.pivot_table(index="date", columns="grp", values=col, aggfunc="sum")
    return w.reindex(columns=[c for c in CHAIN_COLOR if c in w.columns])


def chart_a(chain_daily, events, name="a_supplied_borrowed_by_chain.png",
            subtitle="All versions, USD at 00:00 UTC each day. Supplied = DefiLlama TVL + borrowed. Same scale on both panels.",
            note="Source: DefiLlama. Plasma supplied is understated (see data_quality.md)."):
    sup, bor = _by_focus_chain(chain_daily, "supplied_usd"), _by_focus_chain(chain_daily, "borrowed_usd")
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.4), sharey=True)
    for ax, w, t in [(axes[0], sup, "Supplied"), (axes[1], bor, "Borrowed")]:
        w = w.clip(lower=0)
        ax.stackplot(w.index, w.fillna(0).T.values, colors=[CHAIN_COLOR[c] for c in w.columns],
                     labels=w.columns, linewidth=0)
        ax.set_title(t)
        ax.yaxis.set_major_formatter(billions)
        ax.xaxis.set_major_locator(mdates.YearLocator())
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
        ax.margins(x=0)
    key = _events(list(axes), events)
    axes[1].legend(loc="upper left", frameon=False, fontsize=9, ncols=2)
    _title(fig, "Aave total supplied and total borrowed, by chain", subtitle)
    fig.subplots_adjust(left=0.055, right=0.99, top=0.83, bottom=0.14, wspace=0.05)
    _finish(fig, name, key, note)


def chart_b(chain_daily):
    end = chain_daily.loc[chain_daily["revenue_usd"].notna(), "date"].max()
    start = end - pd.Timedelta(days=364)
    d = chain_daily[(chain_daily["date"] >= start) & (chain_daily["date"] <= end)].groupby("chain")["revenue_usd"].sum().sort_values(ascending=False)
    d = d[d > 0]
    top = d.head(10)
    if len(d) > 10:
        top = pd.concat([top, pd.Series({f"Other ({len(d) - 10} chains)": d.iloc[10:].sum()})])
    share = top / d.sum()
    fig, ax = plt.subplots(figsize=(9, 5.2))
    ax.barh(share.index[::-1], share.values[::-1], color=LINE_A, height=0.62)
    for i, (name, s) in enumerate(share[::-1].items()):
        ax.text(s + 0.008, i, f"{s * 100:.1f}%   ${top[name] / 1e6:,.1f}M", va="center", fontsize=9, color=INK)
    ax.xaxis.set_major_formatter(percent)
    ax.set_xlim(0, share.max() * 1.22)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", visible=True)
    _title(fig, "Share of Aave revenue by chain, latest 12 months",
           f"DefiLlama revenue (fees kept by the Aave treasury), all versions, {start:%d %b %Y} to {end:%d %b %Y}. Total ${d.sum() / 1e6:,.1f}M.")
    fig.subplots_adjust(left=0.17, right=0.98, top=0.86, bottom=0.09)
    _finish(fig, "b_revenue_share_by_chain.png", note="Source: DefiLlama fees API, dailyRevenue by chain.")
    return share, top, start, end


def chart_c(pools, events):
    d = pools[(pools["chain"] == "Ethereum") & (pools["market"] == "Core") & (pools["asset_group"] == "USDC")].set_index("date")
    fig, axes = plt.subplots(2, 1, figsize=(11, 6.6), sharex=True)
    axes[0].plot(d.index, d["utilization"], color=LINE_A, linewidth=1.2)
    axes[0].set_title("Utilization (borrowed / supplied)")
    axes[0].yaxis.set_major_formatter(percent)
    axes[0].set_ylim(0, 1.02)
    axes[1].plot(d.index, d["borrow_apy"], color=LINE_B, linewidth=1.2)
    axes[1].set_title("Variable borrow APY (daily average)")
    axes[1].yaxis.set_major_formatter(percent)
    axes[1].set_ylim(0, None)
    axes[1].xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 7]))
    axes[1].xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    for ax in axes:
        ax.margins(x=0.005)
    key = _events(list(axes), events)
    _title(fig, "USDC on Aave v3 Ethereum (Core market): utilization and borrow APY",
           "Utilization at 00:00 UTC. Borrow APY is the average over each UTC day. Separate panels because the scales differ.")
    fig.subplots_adjust(left=0.06, right=0.985, top=0.84, bottom=0.115, hspace=0.3)
    _finish(fig, "c_usdc_ethereum_utilization_apy.png", key, "Source: Aave v3 Ethereum subgraph (The Graph).")


def chart_d(chain_daily, prices, events):
    bor = chain_daily.groupby("date")["borrowed_usd"].sum(min_count=1)
    d = pd.DataFrame({"borrowed": bor}).join(prices.set_index("date")["aave_usd"]).dropna()
    idx = d / d.iloc[0] * 100
    fig, ax = plt.subplots(figsize=(11, 5.6))
    ax.plot(idx.index, idx["borrowed"], color=LINE_A, linewidth=1.6, label="Total borrowed")
    ax.plot(idx.index, idx["aave_usd"], color=LINE_B, linewidth=1.6, label="AAVE price")
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.yaxis.set_minor_formatter(FuncFormatter(lambda v, _: ""))
    ax.axhline(100, color=INK2, linewidth=0.8)
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.margins(x=0.005)
    for col, color, name in [("borrowed", LINE_A, "Total borrowed"), ("aave_usd", LINE_B, "AAVE price")]:
        ax.annotate(f"{name}  {idx[col].iloc[-1]:,.0f}", xy=(idx.index[-1], idx[col].iloc[-1]), xytext=(6, 0),
                    textcoords="offset points", va="center", fontsize=9, color=INK)
    ax.legend(loc="upper left", frameon=False, fontsize=9)
    key = _events([ax], events)
    _title(fig, "AAVE price and Aave total borrowed, indexed",
           f"Both series = 100 on {idx.index[0]:%d %b %Y}. Log scale. Borrowed is USD across all chains and versions.")
    fig.subplots_adjust(left=0.06, right=0.87, top=0.84, bottom=0.13)
    _finish(fig, "d_aave_price_vs_borrowed_indexed.png", key, "Sources: DefiLlama (borrowed), Coinbase daily open (AAVE price).")
    return idx


def make_all(chain_daily, pools, prices, events):
    CHARTS.mkdir(parents=True, exist_ok=True)
    chart_a(chain_daily, events)
    rev = chart_b(chain_daily)
    chart_c(pools, events)
    return {"revenue_share": rev, "indexed": chart_d(chain_daily, prices, events)}


# ---------------------------------------------------------------- Phase 3 overview charts


def _hbar(ax, values, fmt_label, color=LINE_A):
    v = values[::-1]
    ax.barh(v.index, v.values, color=color, height=0.62)
    for i, (k, x) in enumerate(v.items()):
        ax.text(x + values.max() * 0.012, i, fmt_label(k, x), va="center", fontsize=8.5, color=INK)
    ax.set_xlim(0, values.max() * 1.3)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", visible=True)


def _top_with_other(s, n):
    s = s[s > 0].sort_values(ascending=False)
    if len(s) > n:
        s = pd.concat([s.head(n), pd.Series({f"Other ({len(s) - n})": s.iloc[n:].sum()})])
    return s


def overview_revenue_shares(panel, start, end):
    w = panel[(panel["date"] >= start) & (panel["date"] <= end)]
    by_chain = _top_with_other(w.groupby("chain")["est_revenue_usd"].sum(), 10)
    by_group = w.groupby("asset_group")["est_revenue_usd"].sum().sort_values(ascending=False)
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 5.2), gridspec_kw={"width_ratios": [1.25, 1]})
    for ax, s, t in [(axes[0], by_chain, "By chain"), (axes[1], by_group, "By asset group")]:
        tot = s.sum()
        _hbar(ax, s / tot, lambda k, x, s=s: f"{x * 100:.1f}%  ${s[k] / 1e6:,.1f}M")
        ax.xaxis.set_major_formatter(percent)
        ax.set_title(t)
    _title(fig, "Share of estimated Aave revenue by chain and by asset group",
           f"ESTIMATE: borrowed x average borrow rate x reserve factor, {start:%d %b %Y} to {end:%d %b %Y}. "
           f"Total ${by_group.sum() / 1e6:,.1f}M.")
    fig.subplots_adjust(left=0.1, right=0.98, top=0.82, bottom=0.1, wspace=0.32)
    _finish(fig, "o2_est_revenue_share_chain_asset_group.png",
            note="Excludes flash loan fees, liquidation fees, GHO interest and V4 risk premiums. Sources: The Graph, Aave APIs, DefiLlama.")
    return by_chain, by_group


def overview_util_rates(panel):
    assets = ["USDC", "USDT", "WETH", "WBTC"]
    fig, axes = plt.subplots(2, 4, figsize=(14, 6.4), sharex=True, sharey="row")
    d = panel[(panel["version"] == "v3") & (panel["market"] == "Core") & (panel["date"] >= "2023-01-01")]
    for j, a in enumerate(assets):
        syms = {"USDT": ["USDT", "USDT0", "USD\u20ae0", "USD\u20ae"]}.get(a, [a])
        for chain in FOCUS_CHAINS:
            g = d[(d["chain"] == chain) & d["asset"].isin(syms)].set_index("date").sort_index()
            if g.empty:
                continue
            g = g[~g.index.duplicated()]
            axes[0, j].plot(g.index, g["utilization"].rolling(30, min_periods=20).mean(), color=CHAIN_COLOR[chain], linewidth=1.2, label=chain)
            axes[1, j].plot(g.index, g["borrow_apy"].rolling(30, min_periods=20).mean(), color=CHAIN_COLOR[chain], linewidth=1.2, label=chain)
        axes[0, j].set_title(a)
        axes[1, j].xaxis.set_major_locator(mdates.YearLocator())
        axes[1, j].xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    axes[0, 0].set_ylabel("Utilization")
    axes[1, 0].set_ylabel("Borrow APY")
    axes[0, 0].yaxis.set_major_formatter(percent)
    axes[1, 0].yaxis.set_major_formatter(percent)
    axes[0, 0].set_ylim(0, 1.02)
    axes[1, 0].set_ylim(0, None)
    seen = {}
    for ax in axes[0]:
        for h_, l_ in zip(*ax.get_legend_handles_labels()):
            seen.setdefault(l_, h_)
    l = [c for c in FOCUS_CHAINS if c in seen]
    h = [seen[c] for c in l]
    fig.legend(h, l, loc="upper right", bbox_to_anchor=(0.99, 0.94), ncols=len(l), frameon=False, fontsize=9)
    _title(fig, "Utilization and borrow APY for USDC, USDT, WETH and WBTC on the largest v3 chains",
           "30-day moving average of daily values, Core markets. USDT includes USDT0. A missing line means the asset is not listed on that chain.")
    fig.subplots_adjust(left=0.06, right=0.99, top=0.84, bottom=0.09, wspace=0.08, hspace=0.18)
    _finish(fig, "o3_utilization_borrow_apy_major_assets.png", note="Sources: The Graph (Ethereum, Arbitrum, Base, Monad), Aave API and DefiLlama (Plasma).")


def overview_top_pools(rank, start, end):
    top = rank.head(15)
    labels = top["asset"] + "  |  " + top["chain"] + "  |  " + top["version"]
    s = pd.Series(top["est_revenue_usd"].values, index=labels)
    fig, ax = plt.subplots(figsize=(10.5, 6.4))
    _hbar(ax, s, lambda k, x: f"${x / 1e6:,.2f}M")
    from matplotlib.ticker import MaxNLocator
    ax.xaxis.set_major_locator(MaxNLocator(nbins=6, steps=[1, 2, 5, 10]))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"${v / 1e6:,.0f}M"))
    _title(fig, "Top 15 pools by estimated revenue (asset x chain x version)",
           f"ESTIMATE: borrowed x average borrow rate x reserve factor, {start:%d %b %Y} to {end:%d %b %Y}.")
    fig.subplots_adjust(left=0.27, right=0.98, top=0.86, bottom=0.09)
    _finish(fig, "o4_top15_pools_est_revenue.png",
            note="Excludes flash loan fees, liquidation fees, GHO interest and V4 risk premiums. Sources: The Graph, Aave APIs, DefiLlama.")


def make_overview(panel, chain_panel, events, rank, start, end):
    chart_a(chain_panel, events, name="o1_supplied_borrowed_by_chain_pool_panel.png",
            subtitle="Sum of the pool panel (v2, v3, v4), USD at 00:00 UTC each day. Same scale on both panels.",
            note="Sources: The Graph, Aave APIs, DefiLlama. USD amounts for some pools use DefiLlama prices (see data dictionary).")
    shares = overview_revenue_shares(panel, start, end)
    overview_util_rates(panel)
    overview_top_pools(rank, start, end)
    return shares
