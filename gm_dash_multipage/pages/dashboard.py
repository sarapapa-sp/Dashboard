"""Latest close-of-business snapshot for the landing page."""
import dash
import pandas as pd
import plotly.graph_objects as go
from dash import Input, Output, callback, dcc, html

from report_config import PNL, ROOT

dash.register_page(__name__, path="/", name="Dashboard", nav_icon="dashboard", order=-1)


def chart_panel(title, detail, fig, *, wide=False):
    fig.update_layout(template="plotly_white", font=dict(family="Segoe UI, sans-serif", color="#28433e"),
                      margin=dict(l=10, r=22, t=12, b=25), hoverlabel=dict(bgcolor="#153d36", font_color="white"))
    fig.update_xaxes(automargin=True)
    fig.update_yaxes(automargin=True)
    return html.Section([
        html.H2(title), html.P(detail, className="chart-detail"),
        dcc.Graph(figure=fig, responsive=True, style={"height": "320px", "minHeight": "320px"},
                  config={"displayModeBar": False}),
    ], className="snapshot-chart chart-wide" if wide else "snapshot-chart")


def analysis_charts(frame, snapshot):
    """Plot amounts in mEUR from source data denominated in kEUR."""
    history = frame.pivot_table(index="cobdate", columns="gbl", values="daily",
                                aggfunc="sum", fill_value=0).sort_index().tail(20).div(1000)
    dates = history.index.strftime("%d %b %Y").tolist()
    net = history.sum(axis=1)
    trend = go.Figure()
    palette = ["#3979BD", "#E3A53A", "#28A89B", "#9871B8", "#D77859"]
    for i, field in enumerate(history):
        trend.add_bar(name=str(field), x=dates, y=history[field].tolist(),
                      marker_color=palette[i % len(palette)], hovertemplate="%{y:+,.3f} mEUR<extra>%{fullData.name}</extra>")
    trend.add_scatter(name="Net PNL", x=dates, y=net.tolist(), mode="lines+markers",
                      line=dict(color="#192D49", width=3), marker=dict(size=8, line=dict(color="white", width=1.5)),
                      hovertemplate="%{y:+,.3f} mEUR<extra>Net PNL</extra>")
    trend.update_layout(barmode="relative", hovermode="x unified", bargap=.43,
                        legend=dict(orientation="h", yanchor="bottom", y=1.01),
                        yaxis=dict(title="Daily PNL (mEUR)", zerolinecolor="#677c77"),
                        xaxis=dict(type="category"))
    panels = [chart_panel("Daily PNL and its contributors",
                          f"{len(dates)} available COBs · Bars show each business line’s contribution. The line shows net PNL.",
                          trend, wide=True)]
    if len(history) >= 2:
        change = (history.iloc[-1] - history.iloc[-2]).sort_values()
        moves = go.Figure(go.Bar(x=change.tolist(), y=change.index.tolist(), orientation="h",
                          marker_color=["#C35B67" if x < 0 else "#147D73" for x in change],
                          texttemplate="%{x:+,.3f}", textposition="auto",
                          hovertemplate="%{y}<br>Change %{x:+,.3f} mEUR<extra></extra>"))
        moves.update_layout(xaxis=dict(title="Change in daily PNL (mEUR)", zerolinecolor="#536862"))
        panels.append(chart_panel("Drivers of the latest move",
                                  f"{dates[-2]} to {dates[-1]} · Net change {change.sum():+,.3f} mEUR", moves))
    matrix = snapshot.pivot_table(index="gbl", columns="region", values="daily", aggfunc="sum").div(1000)
    if not matrix.empty:
        limit = max(float(matrix.abs().max().max()), 1)
        grid = go.Figure(go.Heatmap(x=matrix.columns.tolist(), y=matrix.index.tolist(),
                         z=matrix.to_numpy().tolist(), zmin=-limit, zmax=limit,
                         colorscale=[[0,"#E18D96"], [.5,"#FAFAF7"], [1,"#68BCAF"]],
                         xgap=3, ygap=3, showscale=False, hoverongaps=False,
                         texttemplate="%{z:+,.3f}", textfont=dict(color="#152e29"),
                         hovertemplate="%{y} · %{x}<br>Daily PNL %{z:+,.3f} mEUR<extra></extra>"))
        panels.append(chart_panel("Regional contributions by business line",
                                  f"{dates[-1]} · Amounts in mEUR. Teal shows profit and rose shows loss. Hover for exact amounts.", grid))
    return panels


def business_line_section(frame):
    """Keep one daily total per business line, sub-business line and COB."""
    recent = frame.loc[frame.cobdate.isin(frame.cobdate.dropna().drop_duplicates().nlargest(20))]
    totals = (recent.dropna(subset=["gbl"]).assign(
        subbusinessline=lambda x: x.subbusinessline.fillna("Unassigned"))
        .groupby(["cobdate", "gbl", "subbusinessline"], as_index=False)["daily"].sum())
    totals["cobdate"] = totals.cobdate.dt.strftime("%Y-%m-%d")
    lines = sorted(totals.gbl.unique())
    return html.Section([
        html.H2("Sub-business line analysis", className="section-title"),
        html.Label("Business line", htmlFor="dashboard-business-line"),
        dcc.Dropdown(id="dashboard-business-line", options=lines,
                     value=lines[0] if lines else None, clearable=False,
                     style={"maxWidth": "360px"}),
        dcc.Store(id="dashboard-subline-totals", data=totals.to_dict("records")),
        html.Div(id="dashboard-subline-charts", className="snapshot-charts"),
    ])


@callback(Output("dashboard-subline-charts", "children"),
          Input("dashboard-business-line", "value"), Input("dashboard-subline-totals", "data"))
def subline_charts(line, records):
    """Rebuild only the two detail charts when the business line changes."""
    if not records or not line:
        return html.P("No business-line data available.")
    data = pd.DataFrame(records)
    latest = data.cobdate.max()
    chosen = data.loc[data.gbl.eq(line)].copy()
    if chosen.empty:
        return html.P("No data available for the selected business line.")
    chosen["daily"] = chosen.daily.div(1000)
    current = chosen.loc[chosen.cobdate.eq(latest)].sort_values("daily")
    bars = go.Figure(go.Bar(x=current.daily.tolist(), y=current.subbusinessline.tolist(),
                            orientation="h", marker_color=["#b75062" if x < 0 else "#16786c"
                                                          for x in current.daily],
                            hovertemplate="%{y}: %{x:+,.3f} mEUR<extra></extra>"))
    bars.update_xaxes(title="Daily PNL (mEUR)")
    if current.empty:
        bars.add_annotation(text="No observations on this COB", showarrow=False)
    trend = go.Figure()
    dates = sorted(data.cobdate.unique())
    for name, rows in chosen.groupby("subbusinessline"):
        amounts = rows.set_index("cobdate").daily.reindex(dates)
        trend.add_scatter(name=name, x=dates, y=amounts.tolist(), mode="lines+markers",
                          hovertemplate="%{y:+,.3f} mEUR<extra>%{fullData.name}</extra>")
    trend.update_layout(yaxis_title="Daily PNL (mEUR)", hovermode="x unified",
                        legend=dict(orientation="h"))
    return [chart_panel("Daily PNL by sub-business line", f"{line} | COB {latest}", bars),
            chart_panel("Sub-business line trend", f"{line} | Last {len(dates)} available COBs", trend)]


def get_recent_daily(frame):
    # TODO: Call the recent daily data provider here.
    return frame.loc[frame.cobdate.eq(frame.cobdate.max())]


def get_recent_eom(frame):
    # TODO: Call the EOM data provider here; the sample uses the latest daily COB.
    return frame.loc[frame.cobdate.eq(frame.cobdate.max())]


def metric_card(label, value):
    tone = ""
    text = "None" if value is None else f"{value:,.0f}"
    if value is not None and value != 0 and label != "Portfolios":
        tone = " positive" if value > 0 else " negative"
        sign = "+" if value > 0 else "\u2212"
        text = f"{sign}{abs(value):,.0f}"
    return html.Div([html.Span(label), html.Strong(text)], className="snapshot-card" + tone)


def snapshot_section(title, snapshot):
    cards = [(name.upper() + " PNL", snapshot[name].sum()) for name in ("daily", "mtd", "ytd")]
    cards.append(("Portfolios", snapshot["ptf"].nunique()))
    totals = snapshot.groupby("gbl")["daily"].sum().sort_values()
    for label, candidates in (("Largest daily gain", totals[totals > 0].tail(1)),
                              ("Largest daily loss", totals[totals < 0].head(1))):
        if candidates.empty:
            cards.append((label, None))
        else:
            cards.append((f"{label} · {candidates.index[0]}", candidates.iloc[0]))
    return html.Section([
        html.H2(title, className="section-title"),
        html.P(f"COB {snapshot.cobdate.max():%d %b %Y} · {len(snapshot):,} source rows",
               className="page-subtitle"),
        html.Div([metric_card(label, value) for label, value in cards],
                 className="snapshot-cards"),
    ])


def layout(**_):
    title = html.H1("PNL dashboard", className="page-title")
    try:
        df = pd.read_excel(ROOT / "data/sample_pnl.xlsx",
                           usecols=["cobdate", "daily", "mtd", "ytd", "gbl", "subbusinessline", "region", "ptf"])
        dates = pd.to_datetime(df["cobdate"], errors="coerce").dt.normalize()
        latest = dates.max()
        if pd.isna(latest):
            raise ValueError("No valid COB dates in the workbook.")
        df["cobdate"] = dates
        for measure in ("daily", "mtd", "ytd"):
            df[measure] = pd.to_numeric(df[measure], errors="raise")
        snapshot = get_recent_daily(df)
        eom = get_recent_eom(df)
    except (OSError, ValueError) as exc:
        return html.Main([title, html.P(f"Unable to load the PNL snapshot: {exc}", role="alert")],
                         className="content")
    return html.Main([
        title,
        html.Div([snapshot_section("Recent Daily", snapshot),
                  snapshot_section("Recent EOM", eom)], className="snapshot-pair"),
        html.Div(analysis_charts(df, snapshot), className="snapshot-charts"),
        business_line_section(df),
        dcc.Link("Open detailed PNL report →", href=PNL.path),
    ], className="content")


