"""Explore the arrival, recovery and seasonality metrics produced by SQLite."""

from calendar import month_abbr
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

DATA = Path(__file__).resolve().parent / "data" / "processed"
MONTHS = list(month_abbr)[1:]
FOREST, TEAL, EARTH, INK = "#126853", "#5D9288", "#A36835", "#18352B"
SOURCE = "https://mtcp.sarawak.gov.my/web/subpage/webpage_view/258"

st.set_page_config(page_title="Sarawak Tourism Recovery & Seasonality", layout="wide")
st.markdown(
    """
    <style>
    [data-testid="stMainBlockContainer"] {max-width: 1300px; padding-top: 2.6rem;}
    [data-testid="stSidebar"] {border-right: 1px solid #D6DECF;}
    [data-testid="stMetric"] {background: #FFFFFF; padding: 1rem 1.15rem;
        border: 1px solid #DCE4D7; border-top: 3px solid #126853; border-radius: 0.55rem;}
    [data-testid="stMetricValue"] {font-size: clamp(1.35rem, 3.1vw, 2rem);}
    [data-testid="stTabs"] [role="tablist"] {gap: 1rem;}
    [data-testid="stTabs"] [role="tab"] p {font-weight: 650;}
    h1 {letter-spacing: -0.045em;}
    h2, h3 {letter-spacing: -0.025em;}
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data
def load_data():
    tables = {
        name: pd.read_csv(DATA / f"{name}.csv")
        for name in ("monthly_metrics", "period_metrics", "market_recovery", "seasonality")
    }
    arrivals = pd.read_csv(DATA / "cleaned_tourism.csv")
    tables["regions"] = arrivals.loc[arrivals.kind.eq("market"), ["country", "region"]].drop_duplicates()
    return tables


def layout(fig, height=380):
    fig.update_layout(
        template="plotly_white", height=height, margin=dict(l=12, r=18, t=45, b=12),
        font=dict(color=INK, size=13), legend=dict(orientation="h", x=0, y=1.06),
        paper_bgcolor="#FFFFFF", plot_bgcolor="#FFFFFF",
    )
    fig.update_xaxes(showgrid=False, zeroline=False)
    fig.update_yaxes(gridcolor="#E6EBE3", zeroline=False)
    return fig


def percent(value, signed=False):
    if pd.isna(value):
        return "Unavailable"
    return f"{value:+.1f}%" if signed else f"{value:.1f}%"


def format_window(year, month):
    return f"Jan–{MONTHS[month - 1]} {year}"


def plot_trend(monthly, year, level, label, cutoff, comparison_years):
    fig = go.Figure()
    selected = monthly.loc[monthly.level.eq(level) & monthly.segment.eq(label)]
    for display_year, color, dash in comparison_years:
        line = selected.loc[selected.year.eq(display_year)].sort_values("month")
        if display_year != year and cutoff < 12:
            line = line.loc[line.month.le(cutoff)]
        fig.add_scatter(
            name=f"{display_year}" + (" baseline" if display_year == 2019 else ""),
            x=[MONTHS[m - 1] for m in line.month], y=line.visitors,
            mode="lines+markers", line=dict(color=color, width=3 if display_year == year else 2, dash=dash),
            marker=dict(size=6), hovertemplate="%{y:,.0f} arrivals<extra>%{fullData.name}</extra>",
        )
    fig.update_xaxes(categoryorder="array", categoryarray=MONTHS, title=None)
    fig.update_yaxes(title="Visitor arrivals", tickformat="~s", rangemode="tozero")
    fig.update_layout(hovermode="x unified")
    return layout(fig)


def market_table(periods, regions, milestones, year, region):
    market = periods.loc[periods.level.eq("Market") & periods.year.eq(year)].rename(columns={"segment": "country"})
    market = market.merge(regions, on="country", validate="one_to_one").merge(
        milestones, on="country", how="left", validate="one_to_one"
    )
    return market if region == "All regions" else market.loc[market.region.eq(region)]


tables = load_data()
monthly, periods = tables["monthly_metrics"], tables["period_metrics"]
seasonality = tables["seasonality"]
all_arrivals = periods.loc[periods.level.eq("Reported total") & periods.segment.eq("All arrivals")]
years = sorted(all_arrivals.year.unique(), reverse=True)
regions = sorted(tables["regions"].region.unique())

with st.sidebar:
    st.header("Filters")
    year = st.selectbox("Reporting year", years)
    region = st.selectbox("Market region", ["All regions", *regions, "Rest of world"],
                          help="A named region also sets the overview series and filters the market views.")
    population = st.selectbox("Overview population", ["All arrivals", "International", "Domestic"],
                              disabled=region != "All regions")
    floor = st.number_input("Minimum comparison volume", 0, 100_000, 1_000, 500,
                            help="Applies to the 2019 baseline for recovery ranking and prior-year volume for growth.")
    cutoff = int(all_arrivals.loc[all_arrivals.year.eq(year), "last_month"].iloc[0])
    st.caption(f"Reporting window: {format_window(year, cutoff)}")

level, segment = ("Reported total", population) if region == "All regions" else ("Region", region)
current = periods.loc[periods.level.eq(level) & periods.segment.eq(segment) & periods.year.eq(year)].iloc[0]
markets = market_table(periods, tables["regions"], tables["market_recovery"], year, region)
ranked = markets.loc[markets.baseline_visitors.ge(floor) & markets.recovery_pct.notna()].sort_values(
    ["recovery_pct", "visitors", "country"], ascending=[False, False, True]
)
growth = markets.loc[markets.prior_visitors.ge(floor) & markets.yoy_pct.notna()].sort_values(
    ["yoy_pct", "visitors", "country"], ascending=[False, False, True]
)

st.title("Sarawak Tourism Recovery & Seasonality")
st.caption(f"{format_window(year, cutoff)} · {segment} · MTCP Sarawak visitor arrivals")
kpis = st.columns(3)
kpis[0].metric("Visitor arrivals", f"{current.visitors:,.0f}",
               delta=None if pd.isna(current.yoy_pct) else f"{percent(current.yoy_pct, signed=True)} YoY")
kpis[1].metric("Recovery vs same months in 2019", percent(current.recovery_pct))
if growth.empty:
    kpis[2].metric("Top market by YoY growth", "Unavailable")
else:
    leader = growth.iloc[0]
    kpis[2].metric("Top market by YoY growth", leader.country,
                   delta=percent(leader.yoy_pct, signed=True))

overview, market_tab, seasons = st.tabs(["Recovery overview", "Market segmentation", "Seasonality & staffing"])

with overview:
    st.subheader("Monthly arrivals against the 2019 baseline")
    chart_years = [(2019, "#777F76", "dash")]
    if year - 1 in years and year - 1 != 2019:
        chart_years.append((year - 1, TEAL, "solid"))
    if year != 2019:
        chart_years.append((year, FOREST, "solid"))
    if pd.isna(current.recovery_pct):
        chart_years = [(y, c, d) for y, c, d in chart_years if y == year or y != 2019]
    if pd.isna(current.yoy_pct):
        chart_years = [(y, c, d) for y, c, d in chart_years if y != year - 1 or y == 2019]
    st.plotly_chart(plot_trend(monthly, year, level, segment, cutoff, chart_years),
                    width="stretch", config={"displayModeBar": False})
    if pd.isna(current.recovery_pct):
        st.caption("The 2019 comparison is unavailable for this period and market grouping.")
    series = monthly.loc[monthly.level.eq(level) & monthly.segment.eq(segment) & monthly.year.eq(year),
                         ["arrival_date", "visitors", "baseline_visitors", "yoy_pct", "recovery_pct"]]
    st.download_button("Download monthly figures", series.to_csv(index=False), "sarawak-monthly.csv", "text/csv")

with market_tab:
    left, right = st.columns(2)
    with left:
        st.subheader("Recovery vs 2019")
        if ranked.empty:
            st.info("No markets meet the current recovery comparison criteria.")
        else:
            shown = ranked.head(12).sort_values("recovery_pct", kind="stable")
            bar = go.Figure(go.Bar(
                x=shown.recovery_pct, y=shown.country, orientation="h",
                marker_color=[FOREST if v >= 100 else TEAL for v in shown.recovery_pct],
                customdata=shown[["visitors", "baseline_visitors"]],
                hovertemplate="%{y}<br>%{x:.1f}% of 2019<br>%{customdata[0]:,.0f} arrivals"
                              "<br>%{customdata[1]:,.0f} in 2019<extra></extra>",
            ))
            bar.add_vline(x=100, line_dash="dash", line_color=EARTH)
            bar.update_xaxes(title="% of same months in 2019", ticksuffix="%", rangemode="tozero")
            st.plotly_chart(layout(bar, 385), width="stretch", config={"displayModeBar": False})
    with right:
        st.subheader("Volume vs YoY growth")
        if growth.empty:
            st.info("No markets meet the current year-over-year comparison criteria.")
        else:
            scatter = px.scatter(growth, x="visitors", y="yoy_pct", hover_name="country",
                                 hover_data={"visitors": ":,.0f", "yoy_pct": ":.1f", "region": True},
                                 log_x=True, labels={"visitors": "Arrivals (log scale)", "yoy_pct": "YoY growth",
                                                     "region": "Region"})
            scatter.update_traces(marker=dict(size=11, color=FOREST, opacity=0.8))
            scatter.update_yaxes(ticksuffix="%")
            scatter.add_hline(y=0, line_dash="dash", line_color=EARTH)
            st.plotly_chart(layout(scatter, 385), width="stretch", config={"displayModeBar": False})

    st.subheader("Market comparisons")
    st.caption("First recovered year uses complete years from 2022 onward. Rankings use the same months as 2019.")
    st.dataframe(
        markets.sort_values(["recovery_pct", "country"], ascending=[False, True])[
            ["country", "visitors", "baseline_visitors", "recovery_pct", "yoy_pct", "first_recovered_year"]
        ],
        width="stretch", hide_index=True,
        column_config={
            "country": "Market", "visitors": st.column_config.NumberColumn("Arrivals", format="localized"),
            "baseline_visitors": st.column_config.NumberColumn("2019 arrivals", format="localized"),
            "recovery_pct": st.column_config.NumberColumn("Recovery", format="%.1f%%"),
            "yoy_pct": st.column_config.NumberColumn("YoY growth", format="%.1f%%"),
            "first_recovered_year": st.column_config.NumberColumn("First recovered year", format="%d"),
        },
    )

with seasons:
    scope = seasonality.loc[seasonality.level.eq(level) & seasonality.segment.eq(segment)]
    period_start, period_end = seasonality.first_year.min(), seasonality.last_year.max()
    st.subheader(f"Seasonal peaks, {period_start}–{period_end}")
    st.caption("100 is a typical month for the selected series. The chart uses complete recent years.")
    if scope.empty:
        st.info("The selected grouping has no consistent set of markets across the seasonality window.")
    else:
        peak = scope.loc[scope.seasonality_index.idxmax()]
        st.markdown(f"**{MONTHS[int(peak.month) - 1]}** is the peak for {segment.lower()}, averaging "
                    f"**{peak.avg_visitors:,.0f} arrivals** ({peak.seasonality_index:.1f} index).")
        bars = go.Figure(go.Bar(
            x=[MONTHS[m - 1] for m in scope.month], y=scope.seasonality_index,
            marker_color=[FOREST if m == peak.month else TEAL for m in scope.month],
            customdata=scope.avg_visitors,
            hovertemplate="%{x}<br>Index %{y:.1f}<br>%{customdata:,.0f} average arrivals<extra></extra>",
        ))
        bars.add_hline(y=100, line_dash="dash", line_color=EARTH)
        bars.update_yaxes(title="Seasonality index", rangemode="tozero")
        st.plotly_chart(layout(bars, 285), width="stretch", config={"displayModeBar": False})
    names = tables["regions"]
    if region != "All regions":
        names = names.loc[names.region.eq(region)]
    cells = seasonality.loc[seasonality.level.eq("Market") & seasonality.segment.isin(names.country)]
    st.subheader("Monthly seasonality by market")
    if cells.empty:
        st.info("No individual markets in this grouping have a full seasonality history.")
    else:
        grid = cells.pivot(index="segment", columns="month", values="seasonality_index").reindex(columns=range(1, 13))
        heat = go.Figure(go.Heatmap(
            z=grid.to_numpy(), x=MONTHS, y=grid.index, zmid=100,
            colorscale=[[0, "#BA773D"], [0.5, "#F6F4E8"], [1, "#16745E"]],
            xgap=2, ygap=2, colorbar=dict(title="Index"),
            hovertemplate="%{y} · %{x}<br>Index %{z:.1f}<extra></extra>",
        ))
        heat.update_yaxes(autorange="reversed")
        st.plotly_chart(layout(heat, max(270, 95 + 24 * len(grid))), width="stretch",
                        config={"displayModeBar": False})
    st.caption("Use entry-point arrivals alongside property bookings and occupancy when planning staffing.")

st.caption(f"Source: [Ministry of Tourism, Creative Industry and Performing Arts Sarawak]({SOURCE}).")
