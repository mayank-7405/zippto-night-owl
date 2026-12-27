"""Unit economics, experiment readout and bonus analyses. Run after run_queries.py."""
import duckdb, numpy as np, pandas as pd
from scipy import stats

o = pd.read_parquet("data/orders_clean.parquet")
a = pd.read_csv("data/experiment_assignment.csv")
cu = pd.read_csv("data/customers.csv", parse_dates=["signup_date"])
nights = pd.read_parquet("data/store_nights.parquet")
rng = np.random.default_rng(42)
def save(df, name):
    df.to_csv(f"outputs/{name}.csv", index=False); print(f"\n== {name}\n{df.to_string(index=False)}")

o["variable_cm"] = o.net_revenue - o.rider_cost - o.packaging_cost
o["cm"] = o.variable_cm - o.store_cost
post = o[o.post_launch].copy()

# ---------- Unit economics ----------
post["hour_band"] = pd.cut(post.hr, [-1,3,7,11,15,19,23], labels=["00-04 night","04-08","08-12","12-16","16-20","20-24"])
def econ(keys):
    g = post.groupby(keys, observed=True)
    t = g[["gmv","discount","net_revenue","rider_cost","packaging_cost","store_cost","cm"]].mean().round(2)
    t.insert(0, "orders", g.size())
    return t.reset_index()
save(econ("hour_band"), "economics_by_hour_band")
save(econ(["city","is_night"]), "economics_by_city")
w = econ(["week","is_night"]); save(w[w.is_night], "night_economics_by_week")

n = post[post.is_night]
be = []
for city, g in [("All", n)] + list(n.groupby("city")):
    cost = nights.store_cost.sum() if city == "All" else nights[nights.city == city].store_cost.sum()
    sn = cost / 2300
    be.append([city, len(g)/sn, g.variable_cm.mean(), 2300/g.variable_cm.mean()])
save(pd.DataFrame(be, columns=["city","orders_per_store_night","variable_cm_per_order","breakeven_orders_per_store_night"]).round(2), "breakeven")

# ---------- Experiment: one row per ASSIGNED user ----------
u = a[["customer_id","experiment_group"]].merge(cu, on="customer_id")
night = post[post.is_night].groupby("customer_id").agg(night_orders=("order_id","size"), night_gmv=("gmv","sum"),
        night_var_cm=("variable_cm","sum"), night_cm=("cm","sum"))
day = post[~post.is_night].groupby("customer_id").agg(day_orders=("order_id","size"), day_cm=("variable_cm","sum"))
pre = o[~o.post_launch].groupby("customer_id").agg(pre_orders=("order_id","size"), pre_gmv=("gmv","sum"))
u = u.set_index("customer_id").join([night, day, pre]).fillna({c:0 for c in ["night_orders","night_gmv","night_var_cm","night_cm","day_orders","day_cm","pre_orders","pre_gmv"]})
u["converted"] = (u.night_orders > 0).astype(float)
u["total_var_cm"] = u.night_var_cm + u.day_cm
u["treat"] = (u.experiment_group == "free_delivery").astype(int)
T, C = u[u.treat == 1], u[u.treat == 0]

# randomisation checks
checks = [["Sample ratio (50/50) chi-square", len(T), len(C), stats.chisquare([len(T),len(C)]).pvalue],
          ["City mix chi-square", np.nan, np.nan, stats.chi2_contingency(pd.crosstab(u.city,u.treat))[1]]]
for name, col in [("Pre-launch orders per user","pre_orders"),("Pre-launch GMV per user","pre_gmv")]:
    checks.append([name, T[col].mean(), C[col].mean(), stats.ttest_ind(T[col],C[col],equal_var=False).pvalue])
ts = lambda s: (s - pd.Timestamp("2025-01-01")).dt.days
checks.append(["Signup date (days since 2025-01-01)", ts(T.signup_date).mean(), ts(C.signup_date).mean(),
               stats.ttest_ind(ts(T.signup_date), ts(C.signup_date), equal_var=False).pvalue])
save(pd.DataFrame(checks, columns=["check","free_delivery","control","p_value"]).round(4), "randomisation")

def diff_row(name, x, y):
    d = x.mean() - y.mean(); se = np.sqrt(x.var()/len(x) + y.var()/len(y))
    return [name, x.mean(), y.mean(), d, d-1.96*se, d+1.96*se, 100*d/y.mean(), stats.ttest_ind(x,y,equal_var=False).pvalue]
rows = [diff_row(n_, T[c], C[c]) for n_, c in [
    ("Night conversion (share of users with 1+ night order)","converted"),
    ("Night orders per assigned user","night_orders"),
    ("Night variable CM per user, Rs (before fixed store cost)","night_var_cm"),
    ("Night CM per user, Rs (after allocated store cost)","night_cm"),
    ("Day orders per assigned user","day_orders"),
    ("Total variable CM per user, day+night, Rs","total_var_cm")]]

# Ratio metrics (per order): resample USERS, because one user's orders are related
def ratio_row(name, num):
    vals = {}
    for k, g in [("t",T),("c",C)]:
        x, m = g[num].to_numpy(), g.night_orders.to_numpy()
        boot = []
        for _ in range(2000):
            i = rng.integers(0, len(g), len(g)); boot.append(x[i].sum()/m[i].sum())
        vals[k] = (x.sum()/m.sum(), np.array(boot))
    d = vals["t"][0]-vals["c"][0]; bd = vals["t"][1]-vals["c"][1]
    p = 2*stats.norm.sf(abs(d/bd.std()))
    return [name, vals["t"][0], vals["c"][0], d, *np.percentile(bd,[2.5,97.5]), 100*d/abs(vals["c"][0]), p]
rows += [ratio_row("Night AOV, Rs","night_gmv"), ratio_row("Night variable CM per order, Rs","night_var_cm"),
         ratio_row("Night CM per order, Rs (after store cost)","night_cm")]

# CUPED: use pre-launch ordering to shrink noise in frequency
theta = np.cov(u.night_orders, u.pre_orders)[0,1] / u.pre_orders.var()
adj = u.night_orders - theta*(u.pre_orders - u.pre_orders.mean())
rows.append(diff_row("Night orders per user, CUPED-adjusted", adj[u.treat==1], adj[u.treat==0]))
save(pd.DataFrame(rows, columns=["metric","free_delivery","control","difference","ci_low","ci_high","lift_pct","p_value"]).round(5), "experiment")

# Novelty: lift in each week since launch
np_ = post[post.is_night]
weekly = []
matrix = np_.groupby(["customer_id","week"]).size().unstack(fill_value=0).reindex(u.index, fill_value=0)
for k, wk in enumerate(matrix.columns, 1):
    x, y = matrix.loc[u.treat==1, wk], matrix.loc[u.treat==0, wk]
    ratio = x.mean()/y.mean()
    se = np.sqrt(x.var()/len(x)/x.mean()**2 + y.var()/len(y)/y.mean()**2)
    weekly.append([k, str(pd.Timestamp(wk).date()), x.mean(), y.mean(), 100*(ratio-1),
                   100*(ratio*np.exp(-1.96*se)-1), 100*(ratio*np.exp(1.96*se)-1)])
save(pd.DataFrame(weekly, columns=["launch_week","week_start","free_delivery","control","lift_pct","ci_low","ci_high"]).round(4), "novelty_by_week")
# trend test: per user slope of weekly orders, compared between groups
x = np.arange(matrix.shape[1]) - (matrix.shape[1]-1)/2
slope = pd.Series(matrix.to_numpy() @ x / (x**2).sum(), index=matrix.index)
s1, s0 = slope[u.treat==1], slope[u.treat==0]
save(pd.DataFrame([[s1.mean()-s0.mean(), stats.ttest_ind(s1,s0,equal_var=False).pvalue]], columns=["extra_weekly_slope_free_delivery","p_value"]), "novelty_trend_test")

# ---------- Bonus 1: do night users order more during the day too? ----------
u["night_user"] = u.converted == 1
g = u.groupby("night_user")[["pre_orders","day_orders"]].mean()
g.columns = ["pre_orders_per_user_8wk","post_day_orders_per_user_8wk"]
g["change"] = g.iloc[:,1]-g.iloc[:,0]; g["users"] = u.groupby("night_user").size()
save(g.round(4).reset_index(), "bonus_night_users_day_orders")
u["chg"] = u.day_orders - u.pre_orders
did = diff_row("Difference-in-differences: day orders, night users vs others", u[u.night_user].chg, u[~u.night_user].chg)
itt = diff_row("Randomised check: day-order change, free delivery vs control", u[u.treat==1].chg, u[u.treat==0].chg)
save(pd.DataFrame([did,itt], columns=["metric","group_a","group_b","difference","ci_low","ci_high","lift_pct","p_value"]).drop(columns="lift_pct").round(4), "bonus_day_effect")

# ---------- Bonus 2: 4-week night demand forecast (trend + weekday pattern) ----------
daily = post[post.is_night].groupby(post.ts_ist.dt.normalize()).size()
def fit(y, horizon, trend=True):
    t = np.arange(len(y)+horizon); dow = pd.date_range(y.index[0], periods=len(t)).dayofweek
    X = np.column_stack([t if trend else np.zeros(len(t))] + [(dow==d).astype(float) for d in range(7)])
    beta = np.linalg.lstsq(X[:len(y)], np.log(y.values), rcond=None)[0]
    sd = np.std(np.log(y.values) - X[:len(y)]@beta, ddof=8)
    return np.exp(X[len(y):]@beta), sd
bt = []
for name, tr, hist in [("trend + weekday (all history)",True,daily),("weekday average, last 4 weeks",False,None),("trend + weekday, last 4 weeks",True,None)]:
    train = daily[:-14]
    if hist is None: train = train[-28:]
    pred, _ = fit(train, 14, tr)
    bt.append([name, 100*np.mean(np.abs(pred-daily[-14:].values)/daily[-14:].values), tr, hist is None])
bt = pd.DataFrame(bt, columns=["model","mape_pct_last_14_days","trend","recent_only"])
save(bt[["model","mape_pct_last_14_days"]].round(2), "forecast_backtest")
best = bt.loc[bt.mape_pct_last_14_days.idxmin()]
train = daily[-28:] if best.recent_only else daily
pred, sd = fit(train, 28, bool(best.trend))
fc = pd.DataFrame({"date":pd.date_range(daily.index[-1]+pd.Timedelta("1D"), periods=28), "forecast":pred,
                   "low":pred*np.exp(-1.96*sd), "high":pred*np.exp(1.96*sd)}).round({"forecast":1,"low":1,"high":1})
save(fc, "forecast_next_4_weeks")
pd.DataFrame({"date":daily.index,"night_orders":daily.values}).to_csv("outputs/night_daily.csv", index=False)

# ---------- Economics by city x hour band, refund sensitivity, and the fix scenario ----------
save(econ(["city","hour_band"]), "economics_by_city_and_hour_band")
save(post.assign(cm_after_refunds=post.cm - post.refunded).groupby("is_night")[["cm","cm_after_refunds"]].mean().round(2).reset_index(), "refund_sensitivity")

# Scenario: no free delivery (users behave like control); 2 night stores in Gurugram and Hyderabad
paid_ratio = C.night_orders.mean() / u.night_orders.mean()
paid_var_cm = C.night_var_cm.sum() / C.night_orders.sum()
sc = []
for city, g in post[post.is_night].groupby("city"):
    stores_now = 4
    stores_new = 2 if city in ("Gurugram","Hyderabad") else 4
    orders = len(g) * paid_ratio
    now = g.cm.sum()
    new = orders*paid_var_cm - stores_new*56*2300
    sc.append([city, stores_now, stores_new, now, new, stores_new*56*2300/(orders*paid_var_cm)*100])
sc = pd.DataFrame(sc, columns=["city","night_stores_now","night_stores_proposed","night_cm_8wk_now","night_cm_8wk_proposed","order_retention_needed_to_break_even_pct"])
save(sc.round(0), "fix_scenario")
save(pd.DataFrame([[int(r*100), sum(r*len(post[post.is_night & (post.city==c)])*paid_ratio*paid_var_cm - n_*56*2300 for c,n_ in zip(sc.city, sc.night_stores_proposed))] for r in (1.0,0.9,0.8)],
                  columns=["order_retention_pct","night_cm_8wk"]).round(0), "fix_sensitivity")
