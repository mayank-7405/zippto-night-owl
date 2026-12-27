"""Zippto Night Owl dashboard. Run: streamlit run app.py"""
import pandas as pd, plotly.express as px, streamlit as st

st.set_page_config(page_title="Zippto Night Owl", layout="wide")

@st.cache_data
def load():
    o = pd.read_parquet("data/orders_clean.parquet")
    o["contribution"] = o.net_revenue - o.rider_cost - o.packaging_cost - o.store_cost
    o["hour_band"] = pd.cut(o.hr, [-1,3,7,11,15,19,23],
        labels=["00-04 night","04-08","08-12","12-16","16-20","20-24"]).astype(str)
    o["week"] = pd.to_datetime(o.week).dt.strftime("%Y-%m-%d")
    return o

o = load()

def kpis(d):
    per_customer = d.customer_id.value_counts()
    return {"Orders": len(d), "GMV": d.gmv.sum(), "AOV": d.gmv.mean(), "Margin / order": d.contribution.mean(),
            "Repeat rate %": 100*(per_customer >= 2).mean() if len(per_customer) else 0, "On-time %": 100*d.on_time.mean()}

def table(d, by):
    rows = [{by: key, **kpis(g)} for key, g in d.groupby(by)]
    return pd.DataFrame(rows).round(2)

st.title("Zippto Night Owl: are night orders making money?")
st.sidebar.header("Filters")
weeks = sorted(o.week.unique())
city = st.sidebar.multiselect("City", sorted(o.city.unique()), placeholder="All cities")
band = st.sidebar.multiselect("Hour band (IST)", sorted(o.hour_band.unique()), placeholder="All hours")
week = st.sidebar.select_slider("Week (starting)", weeks, value=("2026-09-28", weeks[-1]))
group = st.sidebar.multiselect("Experiment group", ["control","free_delivery"], placeholder="Both groups")

f = o[o.week.between(*week)]
if city: f = f[f.city.isin(city)]
if band: f = f[f.hour_band.isin(band)]
if group: f = f[f.experiment_group.isin(group)]
st.sidebar.caption("Default weeks = since night launch (28 Sep). Margin includes night store cost, spread over each store-week's night orders.")

overview, drill, experiment, answers, forecast, ask = st.tabs(
    ["Overview","Drill-down","Experiment","12 questions","Forecast","Ask the data"])

with overview:
    if f.empty:
        st.info("No orders match these filters.")
    else:
        for label, part in [("All selected orders", f), ("Night (00-04)", f[f.is_night]), ("Day", f[~f.is_night])]:
            if part.empty: continue
            st.subheader(label)
            k = kpis(part)
            for col, (name, value) in zip(st.columns(6), k.items()):
                if name == "Orders": text = f"{value:,}"
                elif name == "GMV": text = f"₹{value/1e7:.2f} Cr"
                elif name in ("AOV","Margin / order"): text = f"₹{value:,.2f}"
                else: text = f"{value:.2f}%"
                col.metric(name, text)
        t = f.groupby(["hour_band","city"], as_index=False).contribution.mean()
        st.plotly_chart(px.bar(t, x="hour_band", y="contribution", color="city", barmode="group",
            title="Contribution margin per order by hour band and city (₹)"), width="stretch")
        t = f.assign(band=f.is_night.map({True:"night",False:"day"})).groupby(["week","band"], as_index=False).contribution.mean()
        st.plotly_chart(px.line(t, x="week", y="contribution", color="band", markers=True,
            title="Margin per order by week (₹)"), width="stretch")

with drill:
    st.write("Pick a city, then a store, to drill down to hours and orders.")
    if not f.empty:
        st.subheader("Cities"); st.dataframe(table(f, "city"), hide_index=True, width="stretch")
        c = st.selectbox("City", sorted(f.city.unique()))
        fc = f[f.city == c]
        st.subheader(f"Stores in {c}"); st.dataframe(table(fc, "store_id"), hide_index=True, width="stretch")
        s = st.selectbox("Store", sorted(fc.store_id.unique()))
        fs = fc[fc.store_id == s]
        st.subheader(f"{s} by hour"); st.dataframe(table(fs, "hr"), hide_index=True, width="stretch")
        st.subheader("Orders (latest 500)")
        st.dataframe(fs.nlargest(500, "ts_ist")[["order_id","ts_ist","gmv","discount","delivery_fee","net_revenue",
            "rider_cost","packaging_cost","store_cost","contribution","on_time","experiment_group"]],
            hide_index=True, width="stretch")

with experiment:
    st.caption("Fixed results for all assigned users since launch (sidebar filters do not apply).")
    st.dataframe(pd.read_csv("outputs/experiment.csv"), hide_index=True, width="stretch")
    w = pd.read_csv("outputs/novelty_by_week.csv")
    fig = px.line(w, x="launch_week", y="lift_pct", markers=True, title="Free delivery lift in night orders by week (95% CI)")
    fig.update_traces(error_y=dict(array=w.ci_high-w.lift_pct, arrayminus=w.lift_pct-w.ci_low))
    st.plotly_chart(fig, width="stretch")
    st.subheader("Randomisation checks")
    st.dataframe(pd.read_csv("outputs/randomisation.csv"), hide_index=True, width="stretch")

with answers:
    st.caption("Fixed official answers (sidebar filters do not apply).")
    for _, r in pd.read_csv("outputs/answer_table.csv").iterrows():
        with st.expander(r.question):
            st.code(r.answer, language="text"); st.code(r["query"], language="sql")

with forecast:
    hist = pd.read_csv("outputs/night_daily.csv"); fc = pd.read_csv("outputs/forecast_next_4_weeks.csv")
    both = pd.concat([hist.rename(columns={"night_orders":"orders"}).assign(series="actual"),
                      fc.rename(columns={"forecast":"orders"}).assign(series="forecast")])
    st.plotly_chart(px.line(both, x="date", y="orders", color="series", title="Night orders per day"), width="stretch")
    st.dataframe(fc, hide_index=True, width="stretch")
    st.caption("Assumes current conditions continue. Holidays and policy changes are not modelled.")

with ask:
    st.write("A rule-based question box (no AI model). Try: *night margin by city*, *aov by week for free delivery*, *on-time in Mumbai by hour*.")
    q = st.text_input("Question").lower()
    if q:
        metrics = {"margin":"Margin / order","aov":"AOV","average order":"AOV","gmv":"GMV","on-time":"On-time %",
                   "on time":"On-time %","repeat":"Repeat rate %","refund":"Refund rate %","order":"Orders"}
        metric = next((v for k, v in metrics.items() if k in q), None)
        dims = {"by city":"city","by week":"week","by hour":"hr","by store":"store_id","by group":"experiment_group"}
        dim = next((v for k, v in dims.items() if k in q), None)
        d, used = o[o.post_launch], ["since launch"]
        for c in o.city.unique():
            if c.lower() in q: d = d[d.city == c]; used.append(c)
        if "night" in q and "day" not in q: d = d[d.is_night]; used.append("night")
        elif "day" in q and "night" not in q: d = d[~d.is_night]; used.append("day")
        if "free" in q: d = d[d.experiment_group == "free_delivery"]; used.append("free delivery")
        elif "control" in q: d = d[d.experiment_group == "control"]; used.append("control")
        if metric is None or d.empty:
            st.warning("I can answer about orders, GMV, AOV, margin, on-time, repeat rate and refund rate.")
        else:
            def value(g):
                return 100*g.refunded.sum()/g.gmv.sum() if metric == "Refund rate %" else kpis(g)[metric]
            st.caption(f"Read as: {metric} | {', '.join(used)}" + (f" | by {dim}" if dim else ""))
            if dim:
                r = pd.DataFrame([{dim: k, metric: round(value(g), 2)} for k, g in d.groupby(dim)])
                st.dataframe(r, hide_index=True); st.plotly_chart(px.bar(r, x=dim, y=metric))
            else:
                st.metric(metric, f"{value(d):,.2f}")
