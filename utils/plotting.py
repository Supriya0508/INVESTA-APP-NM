"""
Shared Plotly styling so every chart looks the same on every page: dark glass panel that
matches the INVESTA cards, light readable text, violet / cyan palette, light fills and hover
that shows x and y values.

Importing this module registers the "investa" template as the Plotly default. Always render
with show_chart(): it applies the colours directly on the figure (Streamlit's theme would
otherwise override template text colours) and keeps charts slightly narrower than the page.
"""
import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

# ---------------- Palette (tuned for a dark background) ----------------
PURPLE = "#8B5CF6"          # violet, main series
BLUE = "#38BDF8"            # sky / cyan, second series
DEEP_PURPLE = "#C084FC"     # light orchid, third series and highlights
DEEP_BLUE = "#6366F1"       # indigo
SOFT_PURPLE = "#A78BFA"
SOFT_BLUE = "#22D3EE"
GREEN = "#34D399"           # bullish / pass
RED = "#F87171"             # bearish / fail
GREY = "#8F8AA8"
INK = "#1B1535"             # dark text, used on light heatmap cells
CHART_TEXT = "#E7E3F7"      # all other chart text
GRID = "rgba(255,255,255,0.07)"
AXIS_LINE = "rgba(255,255,255,0.18)"

PALETTE = [PURPLE, BLUE, DEEP_PURPLE, SOFT_BLUE, DEEP_BLUE, "#F0ABFC", "#7DD3FC", "#A5B4FC", "#E879F9", "#67E8F9"]

# Light, low-opacity fills
PURPLE_FILL = "rgba(139,92,246,0.16)"
BLUE_FILL = "rgba(56,189,248,0.14)"

# Sequential scale for heatmaps on a dark background: brighter always means a higher value
PURPLE_SCALE = [[0.0, "#1E1745"], [0.25, "#36277A"], [0.5, "#5B3FC0"], [0.75, "#8B5CF6"], [1.0, "#D8C8FF"]]

# ---------------- Font sizes (same on every page) ----------------
FONT_SIZE = 14
TITLE_SIZE = 17
LEGEND_SIZE = 13
CHART_WIDTH = 0.94          # charts use 94% of the available width, centred

pio.templates["investa"] = go.layout.Template(layout=dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font=dict(size=FONT_SIZE, color=CHART_TEXT),
    title=dict(font=dict(size=TITLE_SIZE, color=CHART_TEXT)),
    colorway=PALETTE,
    legend=dict(font=dict(size=LEGEND_SIZE)),
    hoverlabel=dict(font=dict(size=13)),
    xaxis=dict(gridcolor=GRID, linecolor=AXIS_LINE, zerolinecolor=AXIS_LINE),
    yaxis=dict(gridcolor=GRID, linecolor=AXIS_LINE, zerolinecolor=AXIS_LINE),
))
pio.templates.default = "plotly_dark+investa"


def _apply_chart_colours(fig):
    """
    Streamlit's theme overrides the template's text colours in the browser, so set every
    background and text colour directly on the figure layout, where it is not overridden.
    """
    axis = dict(color=CHART_TEXT, tickfont=dict(color=CHART_TEXT), title_font=dict(color=CHART_TEXT),
                gridcolor=GRID, linecolor=AXIS_LINE, zerolinecolor=AXIS_LINE)
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=CHART_TEXT, size=FONT_SIZE),
        title_font_color=CHART_TEXT,
        legend=dict(font=dict(color=CHART_TEXT), bgcolor="rgba(0,0,0,0)"),
        hoverlabel=dict(bgcolor="#1E1745", bordercolor=PURPLE, font=dict(color="#FFFFFF", size=13)),
    )
    fig.update_xaxes(**axis)
    fig.update_yaxes(**axis)
    # Subplot titles and annotations without their own colour (heatmap cell labels keep theirs)
    fig.for_each_annotation(lambda a: a.update(font_color=CHART_TEXT) if a.font.color is None else None)
    for trace in fig.data:
        if "colorbar" in trace:
            trace.update(colorbar=dict(tickfont=dict(color=CHART_TEXT), title=dict(font=dict(color=CHART_TEXT))))
        if trace.type == "pie":
            trace.update(outsidetextfont=dict(color=CHART_TEXT))
    return fig


def show_chart(fig, inset=True, **kwargs):
    """
    Render a chart with the INVESTA colours. `inset=True` keeps it at CHART_WIDTH of the
    available width, centred; pass inset=False for charts already inside a narrow column.
    """
    fig = _apply_chart_colours(fig)
    if inset:
        side = (1 - CHART_WIDTH) / 2
        _, mid, _ = st.columns([side, CHART_WIDTH, side])
        with mid:
            st.plotly_chart(fig, theme=None, **kwargs)
    else:
        st.plotly_chart(fig, theme=None, **kwargs)


def style(fig, title=None, y_title=None, x_title=None, height=420, hovermode="x unified",
          y_suffix="", y_prefix="", legend=True):
    """Apply the common layout. Call on every figure before show_chart."""
    fig.update_layout(
        height=height,
        margin=dict(l=14, r=14, t=56 if title else 24, b=14),
        hovermode=hovermode,
        showlegend=legend,
    )
    # Only set a title when there is one: an empty title renders as "undefined" in Streamlit
    if title:
        fig.update_layout(title=dict(text=title, x=0.0, font=dict(size=TITLE_SIZE)))
    if legend:
        fig.update_layout(legend=dict(orientation="h", y=1.02, yanchor="bottom", x=1, xanchor="right"))
    fig.update_xaxes(showspikes=True, spikemode="across", spikethickness=1, spikedash="dot",
                     spikecolor=GREY)
    fig.update_yaxes(ticksuffix=y_suffix, tickprefix=y_prefix)
    if x_title:
        fig.update_xaxes(title=x_title)
    if y_title:
        fig.update_yaxes(title=y_title)
    return fig


def line_chart(df, title=None, y_title=None, y_suffix="", y_prefix="", height=380, hover_fmt=".4f"):
    """Interactive multi-line chart of a DataFrame (one trace per column)."""
    fig = go.Figure()
    for i, col in enumerate(df.columns):
        fig.add_scatter(
            x=df.index, y=df[col], mode="lines", name=str(col),
            line=dict(width=1.3, color=PALETTE[i % len(PALETTE)]), opacity=0.85,
            hovertemplate=f"{y_prefix}%{{y:{hover_fmt}}}{y_suffix}",
        )
    return style(fig, title, y_title, height=height, y_suffix=y_suffix, y_prefix=y_prefix)
