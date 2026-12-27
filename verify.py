"""Independent check: recompute the 12 answers from the raw file in pandas (no SQL) and compare."""
import numpy as np, pandas as pd
o = pd.read_csv("data/orders.csv.gz")
utc = o.created_at.str.endswith("Z")
o["ts"] = pd.to_datetime(o.created_at.str.rstrip("Z"), format="mixed") + pd.to_timedelta(np.where(utc, 330, 0), unit="m")
stores = pd.read_csv("data/stores.csv"); a = pd.read_csv("data/experiment_assignment.csv")
rc = pd.read_csv("data/cost_rider_by_hour.csv").set_index("hour").rider_cost_per_order
o["city"] = o.store_id.map(stores.set_index("store_id").city)   # city taken from the store, not the messy text
u = o.drop_duplicates("order_id")
d = u[(u.status == "DELIVERED") & ~u.is_test].copy()
ref = u[(u.status == "REFUNDED") & ~u.is_test]
d["ref"] = d.order_id.map(-ref.set_index(ref.order_id.str.replace("-R", "")).gmv).fillna(0)
p = d[d.ts >= "2026-09-28"].copy()
p["night"] = p.ts.dt.hour < 4
p["cm"] = 0.22*(p.gmv - p.discount) + p.delivery_fee - p.ts.dt.hour.map(rc) - 7
n, day = p[p.night], p[~p.night]
nights = (p.ts.max().normalize() - pd.Timestamp("2026-09-28")).days + 1
night_cost = 2300 * nights * stores.night_enabled.sum()
city_cost = stores[stores.night_enabled].groupby("city").size() * 2300 * nights
city_cm = (n.groupby("city").cm.sum() - city_cost) / n.groupby("city").size()
net = p.groupby("city").gmv.sum() - p.groupby("city").ref.sum()
reps = n.groupby("customer_id").size()
g = a.set_index("customer_id").experiment_group
per = n.customer_id.map(g).value_counts() / g.value_counts()
print("Q1", len(d))
print("Q2", net.sort_values(ascending=False).round(2).to_dict())
print("Q3", round(100*p.night.mean(), 2))
print("Q4", round(n.gmv.mean(), 2), round(day.gmv.mean(), 2))
for name, x in (("night", n), ("day", day)):
    print("Q5", name, round(100*(x.delivered_minutes <= x.promised_minutes).mean(), 2))
print("Q6", round((n.cm.sum()-night_cost)/len(n), 2), round(day.cm.mean(), 2))
print("Q7", city_cm.idxmin(), round(city_cm.min(), 2))
print("Q8", round(100*(reps >= 2).mean(), 2))
print("Q9", round(100*n.ref.sum()/n.gmv.sum(), 3), round(100*day.ref.sum()/day.gmv.sum(), 3))
print("Q10", len(o) - len(u))
print("Q11", int(utc.sum()))
print("Q12", round(per["free_delivery"], 4), round(per["control"], 4), round(100*(per["free_delivery"]/per["control"]-1), 2))
