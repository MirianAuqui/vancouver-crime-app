import io
import json

import boto3
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
import streamlit as st
import altair as alt

st.set_page_config(page_title="Vancouver Crime 2018–2025", page_icon="🚓", layout="wide")

# ---------- Look and feel (Our World in Data style) ----------
# Playfair Display for titles, Lato for text, grey text on white, thin grey borders.
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Lato:wght@400;700&family=Playfair+Display:wght@600;700&display=swap');
html, body, [class*="css"], .stMarkdown, .stCaption, label, p, li { font-family: 'Lato', sans-serif; }
h1, h2, h3 { font-family: 'Playfair Display', serif !important; color: #08306B !important; font-weight: 600 !important; }
h1 { font-size: 2.3rem !important; }
.kicker { font-family: 'Lato', sans-serif; font-size: 0.75rem; font-weight: 700; letter-spacing: 0.08em;
          text-transform: uppercase; color: #5B5B5B; margin-bottom: -0.6rem; }
.panel-label { font-size: 0.75rem; font-weight: 700; letter-spacing: 0.06em; text-transform: uppercase;
               color: #5B5B5B; margin: 0.6rem 0 0.2rem 0; }
.subtitle { color: #5B5B5B; font-size: 1rem; line-height: 1.45; }
.source { color: #5B5B5B; font-size: 0.8rem; }
.stTabs [data-baseweb="tab"] { font-family: 'Lato', sans-serif; font-size: 0.9rem; }
</style>
""", unsafe_allow_html=True)

# ---------- Data from S3 ----------
BUCKET_NAME = "ie6600-mfag-fall26"  # my S3 bucket (Session 6)
FILE_KEY = "vancouver_crime_2018_2025.csv"
GEO_KEY = "vancouver_neighbourhoods.geojson"


@st.cache_data
def load_data():
    # boto3 reads AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY / AWS_DEFAULT_REGION from environment variables
    s3 = boto3.client("s3")
    response = s3.get_object(Bucket=BUCKET_NAME, Key=FILE_KEY)
# Only the columns the charts use, with compact types: keeps the app under Render's 512 MB free limit
    df = pd.read_csv(response["Body"], usecols=["DATE", "HOUR", "TYPE_SHORT", "NEIGHBOURHOOD"],
                     parse_dates=["DATE"], dtype={"TYPE_SHORT": "category", "NEIGHBOURHOOD": "category",
                                                  "HOUR": "float32"})
    df["YEAR"] = df["DATE"].dt.year.astype("int16")
    df["MONTH"] = df["DATE"].dt.to_period("M").dt.to_timestamp()
    df["WEEKDAY"] = df["DATE"].dt.day_name().astype("category")
    return df


@st.cache_data
def load_geo():
    """Neighbourhood boundaries for the map. Returns None if the file is not in S3 yet."""
    try:
        response = boto3.client("s3").get_object(Bucket=BUCKET_NAME, Key=GEO_KEY)
        return json.load(response["Body"])
    except Exception:
        return None


df = load_data()
neighbourhoods_geo = load_geo()

# ---------- Palettes ----------
# Qualitative to tell selected neighbourhoods apart: colour-blind safe (based on Okabe-Ito, darkened for
# contrast on white), max 5 lines so the chart stays readable. Sequential Blues for counts; diverging for change.
QUALITATIVE = ["#08306B", "#B85C00", "#00785A", "#A8508A", "#2F8FD0"]
TEXT = "#5B5B5B"
LIGHT_GREY = "#DADADA"
BAND = "#F2F2F2"
PERIODS = {"Before COVID": (2018, 2019), "During COVID": (2020, 2021), "After COVID": (2022, 2025)}
CITY = "Vancouver (all neighbourhoods)"

plt.rcParams.update({"axes.edgecolor": "#CCCCCC",
                     "axes.labelcolor": TEXT, "xtick.color": TEXT, "ytick.color": TEXT})


def clean_axes(ax):
    """No chart junk: no top/right borders, light horizontal grid."""
    ax.spines[["top", "right"]].set_visible(False)
    ax.yaxis.grid(True, color="#EEEEEE", linestyle="--")
    ax.set_axisbelow(True)
    ax.tick_params(labelsize=10, length=0)


def show_chart(fig):
    """Save the matplotlib figure as a PNG (120 dpi: sharp but fast) and show it at full card width."""
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=120, bbox_inches="tight")
    plt.close(fig)
    st.image(buf, width="stretch")


def resolve_selection(previous, ticked, all_places):
    """Keep the city row and the neighbourhood rows consistent, like a 'select all' box."""
    city_now, city_before = CITY in ticked, CITY in previous
    if city_now and not city_before:                          # city ticked -> tick every neighbourhood
        return [CITY] + all_places
    if city_before and not city_now:                          # city unticked -> clear everything
        return []
    if city_now and not set(all_places) <= set(ticked):       # a neighbourhood unticked -> no longer "all"
        return [p for p in ticked if p != CITY]
    if not city_now and set(all_places) <= set(ticked):       # every neighbourhood ticked by hand -> "all"
        return [CITY] + all_places
    return ticked


DESCRIPTIONS = {
    "All crimes": "All incident types reported by the Vancouver Police Department.",
    "B&E Commercial": "Breaking and entering into a commercial property with intent to commit an offence.",
    "B&E Residential": "Breaking and entering into a dwelling, house, apartment or garage.",
    "Collision (fatal)": "Vehicle collision or pedestrian struck, with fatality.",
    "Collision (injury)": "Vehicle collision or pedestrian struck, with injury.",
    "Homicide": "A person, directly or indirectly, causes the death of another person.",
    "Mischief": "Willful destruction, damage or defacement of property.",
    "Offence Against a Person": "An attack on a person causing harm, which may include a weapon.",
    "Other Theft": "Theft of personal items (purse, wallet, phone, laptop), shoplifting and similar.",
    "Theft from Vehicle": "Theft of property from a vehicle.",
    "Theft of Bicycle": "Theft of a bicycle.",
    "Theft of Vehicle": "Theft of a vehicle, motorcycle or any motor vehicle.",
}

# ---------- Header ----------
st.markdown('<p class="kicker">Data explorer · Vancouver Police Department open data</p>', unsafe_allow_html=True)
st.title("Before, During and After COVID: Eight Years of Crime in Vancouver")
st.markdown('<p class="subtitle">This app explores almost 300,000 crime incidents reported by the Vancouver '
            'Police Department between 2018 and 2025, before, during and after COVID-19. Identifying when and '
            'where crime concentrates helps city planners, community organizations and residents focus '
            'prevention: patrol timing, street lighting and social programs where they are needed most.</p>',
            unsafe_allow_html=True)

chart_col, panel_col = st.columns([3, 1.3], gap="large")

# ---------- Right panel: filters (built first, because the charts need their values) ----------
with panel_col:
    st.markdown('<p class="panel-label">Crime type</p>', unsafe_allow_html=True)
    crime = st.selectbox("Crime type", ["All crimes"] + sorted(df["TYPE_SHORT"].unique()),
                         label_visibility="collapsed")
    st.caption(DESCRIPTIONS[crime])

    st.markdown('<p class="panel-label">Add / remove neighbourhoods</p>', unsafe_allow_html=True)
    years = st.session_state.get("years", (2018, 2025))
    by_crime = df if crime == "All crimes" else df[df["TYPE_SHORT"] == crime]
    in_years = by_crime[by_crime["YEAR"].between(*years)]

    counts = in_years[in_years["NEIGHBOURHOOD"] != "Unknown"].groupby("NEIGHBOURHOOD").size()
    counts = pd.concat([pd.Series({CITY: len(in_years)}), counts.sort_values(ascending=False)])
    all_places = [n for n in counts.index if n != CITY]

    if "selected" not in st.session_state:                           # first visit: three busiest neighbourhoods
        st.session_state["selected"] = ["Central Business District", "West End", "Strathcona"]
        st.session_state["picker_version"] = 0
    previous = st.session_state["selected"]

    table = pd.DataFrame({"Show": [n in previous for n in counts.index],
                          "Neighbourhood": counts.index, "Incidents": counts.values})
    edited = st.data_editor(
        table, hide_index=True, height=420,
        key=f"picker_{crime}_{years}_{st.session_state['picker_version']}",
        disabled=["Neighbourhood", "Incidents"],
        column_config={"Show": st.column_config.CheckboxColumn("", width=30),
                       "Neighbourhood": st.column_config.TextColumn(width="medium"),
                       "Incidents": st.column_config.NumberColumn("Total", format="%d", width=70)})
    ticked = edited.loc[edited["Show"], "Neighbourhood"].tolist()
    selected = resolve_selection(previous, ticked, all_places)
    st.session_state["selected"] = selected
    if set(selected) != set(ticked):                                   # redraw the table with the new ticks
        st.session_state["picker_version"] += 1
        st.rerun()

    label = "all neighbourhoods" if CITY in selected else f"{len(selected)} selected"
    st.caption(f"Selection: {label} · sorted by incidents in {years[0]}–{years[1]}")

# Rows used by the charts: chosen crime type, years and neighbourhoods.
# With the city row ticked, charts show Vancouver as a whole instead of 25 separate lines.
places = [] if CITY in selected else selected
df_filtered = in_years if (CITY in selected or not places) else in_years[in_years["NEIGHBOURHOOD"].isin(places)]
scope = "all of Vancouver" if (CITY in selected or not places) else f"{len(places)} selected neighbourhood(s)"

# ---------- Left: chart card ----------
with chart_col:
    chart_area = st.container(border=True)
    st.markdown('<p class="panel-label">Years</p>', unsafe_allow_html=True)
    years = st.slider("Years", 2018, 2025, value=years, key="years", label_visibility="collapsed")

with chart_area:
    view = st.segmented_control("Chart", ["📈 Line", "📊 Bar", "🕒 Hour × Day", "🗺️ Map"], default="📈 Line",
                                key="view", label_visibility="collapsed") or "📈 Line"

    # 1. Trend over time: one line per selected entity, labelled at the end (OWID style)
    if view == "📈 Line":
        period = st.segmented_control("Highlight period", list(PERIODS), default="During COVID",
                                      label_visibility="collapsed") or "During COVID"
        st.markdown(f"### Incidents per month, {crime.lower()} · {years[0]}–{years[1]}")
        p_start, p_end = PERIODS[period]
        lo, hi = max(p_start, years[0]), min(p_end, years[1])           # part of the period inside the slider
        span = f"{lo}" if lo == hi else f"{lo}–{hi}"

        all_months = pd.date_range(f"{years[0]}-01-01", f"{years[1]}-12-01", freq="MS")   # months with 0 incidents count too
        lines = {}
        if CITY in selected:
            lines[CITY] = in_years.groupby("MONTH").size().reindex(all_months, fill_value=0)
        for place in places:
            lines[place] = (in_years[in_years["NEIGHBOURHOOD"] == place].groupby("MONTH").size()
                            .reindex(all_months, fill_value=0))

        if not lines:
            st.info("Select at least one neighbourhood (or the city total) in the panel on the right.")
        else:
            if len(lines) > len(QUALITATIVE):
                st.warning(f"Showing the first {len(QUALITATIVE)} selections to keep the chart readable.")
            shown = dict(list(lines.items())[:len(QUALITATIVE)])
            fig, ax = plt.subplots(figsize=(10, 4.6))
            top = max([s.max() for s in shown.values()] + [1])             # at least 1, so the axis never collapses
            if lo <= hi:                                                   # moving band for the chosen period
                band_start, band_end = pd.Timestamp(f"{lo}-01-01"), pd.Timestamp(f"{hi}-12-31")
                ax.axvspan(band_start, band_end, color=BAND, zorder=0)
                ax.text(band_start + (band_end - band_start) / 2, top * 1.08, span,
                        ha="center", color=TEXT, fontsize=9)
            lines_end = max(s.index.max() for s in shown.values() if not s.empty)
            labels = []
            for (name, series), color in zip(shown.items(), QUALITATIVE):
                if series.empty:
                    continue
                ax.plot(series.index, series.values, color=color, linewidth=2)
                labels.append([series.values[-1], name.replace(" (all neighbourhoods)", ""), color])
            labels.sort()                                                  # nudge end labels apart so they never overlap
            for i in range(1, len(labels)):
                labels[i][0] = max(labels[i][0], labels[i - 1][0] + top * 0.06)
            for y, name, color in labels:                                  # direct labels instead of a legend
                ax.text(lines_end + pd.Timedelta(days=25), y, name, color=color, fontsize=10, va="center")
            ax.set_ylim(0, top * 1.15)                                    # honest axis: starts at zero
            start = pd.Timestamp(f"{years[0]}-01-01")                     # x axis ends at the last month (no 2026)
            ax.set_xlim(start - pd.Timedelta(days=20), lines_end + pd.Timedelta(days=20))
            ticks = pd.date_range(start, lines_end, freq="YS")             # one tick per year, on Jan 1
            ax.set_xticks(ticks)
            ax.set_xticklabels([t.year for t in ticks])
            ax.set_ylabel("")
            clean_axes(ax)
            show_chart(fig)
            if lo <= hi:                                                   # average per month inside the band
                means = {name.replace(" (all neighbourhoods)", ""): s[(s.index.year >= lo) & (s.index.year <= hi)].mean()
                         for name, s in shown.items()}
                decimals = 0 if max(means.values()) >= 10 else (1 if max(means.values()) >= 1 else 2)
                averages = [f"{name}: {mean:,.{decimals}f}" for name, mean in means.items()]
                st.caption(f"Average incidents per month, {period.lower()} ({span}) — " + " · ".join(averages))
            else:
                st.caption(f"{period} ({p_start}–{p_end}) is outside the selected years.")


    # 2. Amounts / comparison: ranked bars, selected neighbourhoods highlighted
    elif view == "📊 Bar":
        compare = st.segmented_control("Compare", ["Neighbourhoods", "Crime types"], default="Neighbourhoods",
                                       label_visibility="collapsed") or "Neighbourhoods"
        n_months = (years[1] - years[0] + 1) * 12                      # all months in the range, not only months with incidents
        if compare == "Neighbourhoods":
            st.markdown(f"### Average incidents per month by neighbourhood, {crime.lower()}")
            values = (in_years[in_years["NEIGHBOURHOOD"] != "Unknown"].groupby("NEIGHBOURHOOD").size() / n_months)
            highlight = {p: QUALITATIVE[(([CITY] if CITY in selected else []) + places).index(p) % len(QUALITATIVE)]
                         for p in places}
        else:
            st.markdown(f"### Average incidents per month by crime type, {scope}")
            values = df_filtered.groupby("TYPE_SHORT").size() / n_months
            highlight = {}
        values = values.sort_values()
        if values.empty:
            st.info("No incidents match the current selection.")
        else:
            fig, ax = plt.subplots(figsize=(10, 0.32 * len(values) + 0.8))
            colors = [highlight.get(name, QUALITATIVE[0] if not highlight else LIGHT_GREY) for name in values.index]
            bars = ax.barh(values.index, values.values, color=colors, height=0.7)
            decimals = 0 if values.max() >= 10 else (1 if values.max() >= 1 else 2)   # small averages need decimals
            ax.bar_label(bars, labels=[f"{v:,.{decimals}f}" for v in values.values], padding=3, color=TEXT, fontsize=9.5)
            ax.set_xlim(0, values.max() * 1.12)                          # bars start at zero
            ax.spines[["top", "right", "bottom"]].set_visible(False)
            ax.set_xticks([])
            ax.tick_params(labelsize=9.5, length=0)
            show_chart(fig)
            if highlight:
                st.caption("Coloured bars: your selected neighbourhoods, same colours as the line chart.")

    # 3. Distribution: hour × weekday heatmap (sequential palette)
    elif view == "🕒 Hour × Day":
        st.markdown(f"### When incidents happen, {crime.lower()} · {scope}")
        timed = df_filtered.dropna(subset=["HOUR"])
        if timed.empty:
            st.info("No time information for this selection: VPD does not publish the time of "
                    "offences against a person or homicides, to protect privacy.")
        else:
            days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
            grid = (timed.assign(HOUR=timed["HOUR"].astype(int))
                         .pivot_table(index="WEEKDAY", columns="HOUR", values="DATE", aggfunc="count", fill_value=0)
                         .reindex(index=days, columns=range(24), fill_value=0))
            fig, ax = plt.subplots(figsize=(11, 3.8))
            sns.heatmap(grid, cmap="Blues", linewidths=0.5, linecolor="white",
                        cbar_kws={"label": "Incidents"}, ax=ax)
            ax.set_xlabel("Hour of day (0 = midnight)")
            ax.set_ylabel("")
            ax.tick_params(labelsize=9.5, length=0)
            show_chart(fig)
            st.caption("The midnight column is likely inflated: incidents without an exact time tend to be "
                       "recorded at 00:00. Offences against a person have no time in the source data.")

    # 4. Geographic: % change by neighbourhood, first vs last year of the slider (hover = tooltip + highlight)
    elif view == "🗺️ Map":
        first, last = years
        st.markdown(f"### Change in incidents, {first} → {last}, {crime.lower()}")
        if neighbourhoods_geo is None:
            st.info("Map boundaries not found in S3 (vancouver_neighbourhoods.geojson).")
        else:
            before = by_crime[by_crime["YEAR"] == first].groupby("NEIGHBOURHOOD").size()
            recent = by_crime[by_crime["YEAR"] == last].groupby("NEIGHBOURHOOD").size()
            change = ((recent.reindex(before.index, fill_value=0) - before) / before * 100)[before >= 15]

            shapes, labels = [], []
            for feature in neighbourhoods_geo["features"]:
                name = feature["properties"]["NEIGHBOURHOOD"]
                value = change.get(name)
                ring = np.array(feature["geometry"]["coordinates"][0])
                xs, ys = ring[:, 0], ring[:, 1]
                cross = xs[:-1] * ys[1:] - xs[1:] * ys[:-1]               # shoelace terms: area sign + centroid
                if cross.sum() > 0:                                       # Altair needs clockwise rings,
                    ring = ring[::-1]                                     # otherwise the shape fills the world
                shapes.append({"type": "Feature",
                               "geometry": {"type": "Polygon", "coordinates": [ring.tolist()]},
                               "properties": {
                    "name": name,
                    "change": None if value is None else round(float(value), 1),
                    "before": int(before.get(name, 0)), "recent": int(recent.get(name, 0)),
                    "selected": name in places}})
                if value is not None:                                    # label at the polygon centroid
                    labels.append({"lon": ((xs[:-1] + xs[1:]) * cross).sum() / (3 * cross.sum()),
                                   "lat": ((ys[:-1] + ys[1:]) * cross).sum() / (3 * cross.sum()),
                                   "text": f"{value:+.0f}%"})

            if first == last:
                st.info("Choose a range of at least two years to compare.")
            elif change.empty:
                st.info("Not enough incidents for this crime type to compare neighbourhoods.")
            else:
                limit = float(max(abs(change.min()), abs(change.max()), 1))
                hover = alt.selection_point(on="pointerover", fields=["properties.name"], empty=False)
                base = alt.Chart(alt.Data(values=shapes)).mark_geoshape(stroke="white", strokeWidth=1).encode(
                    color=alt.condition("datum.properties.change === null", alt.value("#E8E8E8"),
                                        alt.Color("properties.change:Q", title="Change (%)",
                                                  scale=alt.Scale(scheme="redblue", reverse=True,
                                                                  domain=[-limit, limit], domainMid=0))),
                    stroke=alt.condition(hover, alt.value("#222222"), alt.value("white")),
                    strokeWidth=alt.condition(hover, alt.value(2.5), alt.value(1)),
                    tooltip=[alt.Tooltip("properties.name:N", title="Neighbourhood"),
                             alt.Tooltip("properties.change:Q", title="Change (%)", format="+.1f"),
                             alt.Tooltip("properties.before:Q", title=f"Incidents {first}", format=","),
                             alt.Tooltip("properties.recent:Q", title=f"Incidents {last}", format=",")],
                ).add_params(hover)
                text = alt.Chart(pd.DataFrame(labels)).mark_text(fontSize=11, color="#222222").encode(
                    longitude="lon:Q", latitude="lat:Q", text="text:N")
                outline = alt.Chart(alt.Data(values=shapes)).mark_geoshape(
                    filled=False, stroke="#08306B", strokeWidth=3
                ).transform_filter("datum.properties.selected")
                # fixed size: renders correctly inside a hidden tab
                chart = (base + outline + text).project(type="mercator").properties(width=620, height=480)
                st.altair_chart(chart)
                st.caption(f"Hover over a neighbourhood for details. Blue: fewer incidents in {last} than in {first}; "
                           f"red: more. Grey: fewer than 15 incidents in {first}. "
                           "Thick outline: neighbourhoods selected in the filters.")

    source_col, download_col = st.columns([3, 1])
    source_col.markdown('<p class="source"><b>Data source:</b> Vancouver Police Department Open Data (GeoDASH), '
                        '2018–2025 · locations offset by VPD to protect privacy.</p>', unsafe_allow_html=True)
    download_col.download_button("⬇ Download", lambda: df_filtered.to_csv(index=False), "vancouver_crime_selection.csv",
                                 "text/csv", width="stretch")

# ---------- Takeaway ----------
st.markdown("## What the data says")
st.markdown('<p class="subtitle">Crime in Vancouver fell during the pandemic and has not returned to its '
            'pre-COVID level: incidents in 2024–25 were 28% below 2018–19, and 22 of 24 neighbourhoods are '
            'still below their pre-COVID numbers. The drop came mostly from property crime tied to cars, bikes '
            'and homes (theft from vehicles −64%, bicycle theft −62%, residential break-ins −60%), while '
            '"other theft", which includes shoplifting, grew 17% and offences against a person rose 6%. '
            'Incidents still concentrate downtown and on weekday evenings (peak: Friday, 5–7 pm), so prevention '
            'efforts focused on those places and hours reach the largest share of incidents.</p>',
            unsafe_allow_html=True)