"""Builds report/Zippto_Night_Owl_Report.pdf from the files in outputs/. Page 1 is the CFO memo."""
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Preformatted
from reportlab.graphics.shapes import Drawing
from reportlab.graphics.charts.barcharts import VerticalBarChart

ss = getSampleStyleSheet()
body = ParagraphStyle("b", parent=ss["BodyText"], fontSize=10, leading=13, spaceAfter=4)
h1 = ParagraphStyle("h1", parent=ss["Heading1"], fontSize=15, spaceAfter=6)
h2 = ParagraphStyle("h2", parent=ss["Heading2"], fontSize=11.5, spaceBefore=6, spaceAfter=3)
small = ParagraphStyle("s", parent=body, fontSize=8, leading=10)
code = ParagraphStyle("c", fontName="Courier", fontSize=7, leading=8.4, backColor=colors.HexColor("#f3f4f6"), borderPadding=4, spaceBefore=4, spaceAfter=10)
P = lambda t, s=body: Paragraph(t, s)
story = []
read = lambda n: pd.read_csv(f"outputs/{n}.csv")

def table(rows, widths=None):
    data = [[Paragraph(str(c), small) for c in r] for r in rows]
    t = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
    t.setStyle(TableStyle([("GRID",(0,0),(-1,-1),.4,colors.HexColor("#cbd5e1")), ("BACKGROUND",(0,0),(-1,0),colors.HexColor("#e8eefc")), ("VALIGN",(0,0),(-1,-1),"TOP")]))
    return t
def frame(df, names, widths=None, fmt=None):
    rows = [names] + [[(f"{v:,.2f}" if isinstance(v, float) else v) for v in r] for r in df.itertuples(index=False)]
    return table(rows, widths)

# ---- Page 1: CFO memo ----
story += [P("CFO memo: Zippto Night Owl (00:00-04:00)", h1),
 P("To: CFO &nbsp;&nbsp; Data: orders from 28 Sep to 22 Nov 2026 (8 weeks, cleaned)"),
 P("Decision", h2),
 P("<b>End free night delivery now. Do not keep nights in their current form.</b> Run a 6-week pilot that charges the Rs 25 fee and cuts Gurugram and Hyderabad from 4 night stores to 2. Close night delivery if night margin is still below zero in week 6."),
 P("Three pieces of evidence", h2),
 P("<b>1. Nights lose money.</b> Contribution is <b>-Rs 21.52 per night order</b> against +Rs 97.17 by day, about Rs 6.3 lakh lost in 8 weeks, and negative in all four cities. Riders cost Rs 58 (day mostly Rs 34) and store cost adds Rs 70 per order. A night store averages 32.7 orders; break-even is about 47."),
 P("<b>2. Free delivery buys a fading bump.</b> It raised night orders per user by 14.9% (95% CI about 10% to 19%), but the weekly lift fell from 37% in week 1 to 0% in week 8. It did not clearly raise the share of users who try nights (+0.35 points, p = 0.38). Night contribution per assigned user fell by Rs 19.03."),
 P("<b>3. Little sign of a wider habit.</b> 85.7% of night customers ordered at night twice or more, which supports Growth on repeat use. But their day orders did not rise compared with other users (difference -0.05 orders per user, 95% CI -0.11 to +0.01), and weekly night orders slipped from 3,946 to 3,538."),
 P("What the pilot is worth (estimate over 8 weeks, night contribution)", h2),
 table([["Option","Night contribution"],["Today (free delivery for half, 16 stores)","-Rs 6.3 lakh"],["Fee charged, 12 stores, all expected orders kept","+Rs 1.5 lakh"],["Same, 90% of orders kept","-Rs 0.2 lakh"],["Same, 80% of orders kept","-Rs 1.9 lakh"]],[300,140]),
 P("The margin for error is thin. Gurugram and Hyderabad need to keep 85% and 88% of orders after closing stores, Bengaluru needs 89%, and Mumbai only just breaks even. Test a small night fee increase in Mumbai."),
 P("Risks", h2),
 P("Customers of closed stores may stop ordering or get slower delivery. Closing nights altogether could push some users to competitors. The order estimate assumes everyone behaves like the paying control group. Refunds are higher at night (2.72% vs 1.81% of GMV); counting them, the night loss is Rs 34.44 per order."),
 PageBreak()]

# ---- Data quality ----
story += [P("1. Data quality (M1)", h1),
 table([["Issue","Rows affected","Fix"],
  ["Duplicate order rows (1,133 exact copies; the rest differ only in time format or city spelling)","3,702","Keep one row per order_id, after unifying time zone and city"],
  ["UTC timestamps (legacy_pos, ending in Z) mixed with IST (app)","102,224 raw","Add 5 h 30 min. Without this, 17,710 rows get the wrong night/day flag and 10,423 the wrong date"],
  ["City spellings (Bombay, BLR, Gurgaon, Hyd, lower case and others)","102,359 raw","Map to four city names; checked against the store's city"],
  ["Of which: trailing space ('bengaluru ', 'hyderabad ')","20,665 raw","trim() before mapping"],
  ["Test orders (is_test, customer C_TEST_QA, GMV Rs 1)","917 raw (900 after de-duplication)","Excluded"],
  ["Refunds stored as negative rows (order_id ending -R)","10,128 raw (10,005 unique)","Removed from order counts, then joined back to the original order"],
  ["Cancelled orders","8,793 raw (8,661 unique, non-test)","Excluded: only delivered orders are analysed"]],[220,95,200]),
 Spacer(1,8), P("Counts before and after", h2),
 table([["Stage","Rows"],["Raw file","340,249"],["After removing duplicates","336,547"],["After removing test orders","335,647"],["After removing refund rows","325,642"],["After removing cancelled orders (final)","316,981"]],[260,90])]

# ---- Unit economics ----
e = read("economics_by_hour_band")
cols = ["Orders","GMV","Discount","Net rev.","Rider","Pack","Store","Margin"]
story += [PageBreak(), P("2. Unit economics since launch (M2)", h1),
 P("Per order, in Rs. Net revenue = 22% of (GMV - discount) + delivery fee. Margin = net revenue - rider - packaging - night store cost. Store cost is Rs 2,300 x 16 stores x 56 nights = Rs 20,60,800, spread over each store-week's night orders."),
 frame(e, ["Hour band"]+cols, [75]+[55]*8), Spacer(1,8)]
c = read("economics_by_city"); c["is_night"] = c.is_night.map({True:"Night",False:"Day"})
story += [frame(c, ["City","Band"]+cols, [65,40]+[52]*8), Spacer(1,8)]
d = Drawing(470, 170); ch = VerticalBarChart(); ch.x, ch.y, ch.width, ch.height = 40, 25, 410, 130
ch.data = [list(e.cm)]; ch.categoryAxis.categoryNames = list(e.hour_band); ch.categoryAxis.labelAxisMode = "low"
ch.categoryAxis.labels.fontSize = 7; ch.valueAxis.valueMin = -40; ch.valueAxis.valueMax = 120; ch.bars[0].fillColor = colors.HexColor("#2563eb")
d.add(ch); story += [P("Margin per order by hour band (Rs)", h2), d,
 P("<b>Night orders are not margin-positive.</b> Before store cost a night order earns Rs 48.71; store cost of Rs 70.23 turns it negative."),
 P("Break-even by city", h2), frame(read("breakeven"), ["City","Orders per store-night","Margin before store cost","Break-even orders"], [90,120,130,100])]

h = read("economics_by_city_and_hour_band").pivot(index="city", columns="hour_band", values="cm").reset_index()
story += [Spacer(1,6), P("Margin per order (Rs) by city and hour band", h2), frame(h, ["City"]+list(h.columns[1:]), [80]+[70]*6)]

# ---- Answer table ----
answers = ["316,981","Bengaluru 3,21,23,772 > Mumbai 2,91,64,027 > Gurugram 1,70,17,373 > Hyderabad 1,68,15,853 (Rs)","16.89%","Night Rs 475.08; day Rs 575.30","Night 80.31%; day 66.58%","Night -Rs 21.52; day Rs 97.17","Hyderabad (-Rs 52.14)","85.72% (7,687 of 8,968)","Night 2.719%; day 1.810%","3,702","102,224","Free delivery 0.7467; control 0.6501; lift 14.85%"]
at = read("answer_table")
story += [PageBreak(), P("3. The 12 business questions (M3)", h1),
 table([["#","Question","Answer"]] + [[i+1, q.split(" ",1)[1], a] for i,(q,a) in enumerate(zip(at.question, answers))], [22,200,290]),
 P("Night on-time is higher partly because night orders are promised in 15 minutes and day orders in 10, so the two figures are not a like-for-like speed comparison."),
 P("Queries (run after sql/01_clean.sql)", h2)]
for q, sql in zip(at.question, at["query"]):
    story += [P(q, small), Preformatted(sql, code, maxLineLength=110, newLineChars="")]

# ---- Experiment ----
ex = read("experiment"); r = read("randomisation"); w = read("novelty_by_week")
story += [PageBreak(), P("4. Experiment: free night delivery vs control (M4)", h1), P("Randomisation", h2),
 table([["Check","Free delivery","Control","p-value"]]+[[x.check, "-" if pd.isna(x.free_delivery) else f"{x.free_delivery:,.2f}", "-" if pd.isna(x.control) else f"{x.control:,.2f}", f"{x.p_value:.4f}"] for x in r.itertuples()],[220,85,85,60]),
 P("Group sizes, city mix and pre-launch ordering are balanced. Signup date differs by about 3 days on average (p = 0.009). The gap is small, and adjusting frequency for pre-launch ordering (CUPED) leaves the result unchanged."),
 P("Effects (users as assigned)", h2),
 table([["Metric","Free","Control","Difference (95% CI)","p"]]+[[x.metric, f"{x.free_delivery:,.3f}", f"{x.control:,.3f}", f"{x.difference:,.3f} ({x.ci_low:,.3f} to {x.ci_high:,.3f})", "<0.001" if x.p_value<.001 else f"{x.p_value:.3f}"] for x in ex.itertuples()],[195,60,60,155,42]),
 P("Method: Welch t-test and normal 95% interval for per-user metrics. Per-order metrics use 2,000 bootstrap resamples of users, because one user's orders are related. Several metrics are tested, so results near p = 0.05 (total contribution) are weaker evidence. AOV and per-order margin compare the orders placed, and free delivery may change who orders."),
 P("Novelty effect", h2),
 table([["Week","Week start","Free","Control","Lift %","95% CI %"]]+[[x.launch_week, x.week_start, f"{x.free_delivery:.4f}", f"{x.control:.4f}", f"{x.lift_pct:.1f}", f"{x.ci_low:.1f} to {x.ci_high:.1f}"] for x in w.itertuples()],[40,75,55,55,50,110]),
 P(f"The gap between groups shrinks every week on average (trend p &lt; 0.001). By week 8 no lift is detectable. This is a novelty effect, so the 8-week average of 14.9% overstates the lasting effect.")]

# ---- Dashboard, bonus, AI ----
b = read("bonus_night_users_day_orders"); bt = read("forecast_backtest"); fc = read("forecast_next_4_weeks")
story += [PageBreak(), P("5. Dashboard (M5)", h1), P("Streamlit app (app.py): orders, GMV, AOV, margin per order, repeat rate and on-time %, filtered by city, hour band, week and experiment group, with drill-down from city to store to hour to order."),
 P("6. Bonus analyses", h1), P("Do night users order more by day?", h2),
 table([["Night user","Pre-launch orders per user (8 wk)","Day orders per user since launch (8 wk)","Change","Users"]]+[["Yes" if x.night_user else "No", f"{x.pre_orders_per_user_8wk:.3f}", f"{x.post_day_orders_per_user_8wk:.3f}", f"{x.change:+.3f}", f"{x.users:,}"] for x in b.itertuples()],[60,130,140,60,55]),
 P("No evidence that they do. Night users were not randomly chosen, so this comparison is not causal. The randomised comparison (free delivery vs control) also shows no clear change in day orders (+0.039 per user, 95% CI -0.011 to +0.089)."),
 P("4-week night demand forecast", h2),
 P(f"Log-linear trend with a weekday pattern, fitted on the last 4 weeks. Error on the latest 14 days held out: {bt.mape_pct_last_14_days.min():.2f}% (MAPE). The model was chosen on that same period, so real error may be higher. Forecast 23 Nov to 20 Dec: about {fc.forecast.mean():,.0f} night orders a day, {fc.forecast.sum():,.0f} in total. It assumes current policy and does not model holidays."),
 P("Ask the data", h2), P("A rule-based question box in the dashboard (no AI model or API key). It shows how it read each question."),
 P("7. AI judgment (M7)", h1),
 P("<b>Where AI helped:</b> Claude (Anthropic) wrote the SQL, the Python analysis, the dashboard and the first draft of this report, and ran the calculations."),
 P("<b>How it was checked:</b> all 12 answers were recomputed from the raw file by separate pandas code (verify.py) and matched. Allocated store cost adds back to exactly Rs 20,60,800. Order city was compared with store city. Dashboard figures were compared with the query answers. Both code paths were written by AI, so this catches coding slips but not a shared wrong definition."),
 P("<b>One place it was wrong:</b> its first city mapping left 'bengaluru ' and 'hyderabad ' (trailing space) unmapped, affecting 20,665 rows and splitting two cities in two. Comparing order city with store city exposed it; adding trim() fixed it.")]

doc = SimpleDocTemplate("report/Zippto_Night_Owl_Report.pdf", pagesize=A4, leftMargin=40, rightMargin=40, topMargin=36, bottomMargin=36, title="Zippto Night Owl report")
doc.build(story)
