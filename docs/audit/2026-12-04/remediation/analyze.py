import json, datetime as dt, statistics, collections, re
rows=json.load(open('pr_stage_raw.json'))
P=lambda s: dt.datetime.fromisoformat(s.replace("Z","+00:00")) if s else None
cut=dt.datetime(2026,11,28,tzinfo=dt.timezone.utc)
end=dt.datetime(2026,12,4,16,12,tzinfo=dt.timezone.utc)
def kind(r):
    t=r["title"].lower()
    if t.startswith("lease"): return "lease"
    if t.startswith(("verify:","slice(")) : return "slice"
    if re.match(r"(feat|fix)\(", t) : return "feat/fix"
    if t.startswith(("docs","chore","ci","test","release")): return "docs/chore"
    return "other"
def q(xs,p):
    xs=sorted(xs)
    if not xs: return None
    k=(len(xs)-1)*p; f=int(k); c=min(f+1,len(xs)-1); return round(xs[f]+(xs[c]-xs[f])*(k-f),2)
out=collections.defaultdict(dict)
for r in rows:
    r["kind"]=kind(r); r["win"]="pre" if P(r["created"])<cut else "post"
    revs=sorted(r.get("reviews") or [],key=lambda x:x["t"] or "")
    r["n_reviews"]=len(revs); r["n_heads"]=len({x["c"] for x in revs})
    r["n_changes"]=sum(1 for x in revs if (x["b"] or "").startswith("CHANGES"))
    r["bot_review"]=any(x["u"]=="rizzstack-reviewer[bot]" for x in revs)
    c=P(r["created"]); m=P(r["merged"])
    r["h_to_merge"]=(m-c).total_seconds()/3600 if m else None
    r["h_to_first_review"]=(P(revs[0]["t"])-c).total_seconds()/3600 if revs and revs[0]["t"] else None
    if m and revs:
        before=[x for x in revs if x["t"] and P(x["t"])<=m]
        r["h_last_review_to_merge"]=(m-P(before[-1]["t"])).total_seconds()/3600 if before else None
    else: r["h_last_review_to_merge"]=None
res={}
for win in ("pre","post"):
    for k in ("ALL","lease","slice","feat/fix","docs/chore","other"):
        S=[r for r in rows if r["win"]==win and (k=="ALL" or r["kind"]==k)]
        if not S: continue
        M=[r for r in S if r["merged"]]
        def col(f): return [r[f] for r in S if r[f] is not None]
        res[f"{win}:{k}"]=dict(opened=len(S),merged=len(M),merge_rate=round(len(M)/len(S),2),
          open_to_merge_p50=q([r["h_to_merge"] for r in M],.5),open_to_merge_p90=q([r["h_to_merge"] for r in M],.9),
          first_review_p50=q(col("h_to_first_review"),.5),first_review_p90=q(col("h_to_first_review"),.9),
          lastreview_to_merge_p50=q(col("h_last_review_to_merge"),.5),lastreview_to_merge_p90=q(col("h_last_review_to_merge"),.9),
          reviews_per_pr_p50=q([r["n_reviews"] for r in S],.5),review_heads_p90=q([r["n_heads"] for r in S],.9),
          changes_total=sum(r["n_changes"] for r in S),commits_p50=q([r.get("commits") or 0 for r in S],.5),commits_p90=q([r.get("commits") or 0 for r in S],.9),
          bot_reviewed=sum(r["bot_review"] for r in S),
          repos=dict(collections.Counter(r["repo"] for r in S)))
json.dump(res,open('stage_summary.json','w'),indent=1)
json.dump(rows,open('pr_stage_rows.json','w'),indent=1)
for k,v in res.items(): print(k, {a:v[a] for a in ('opened','merged','merge_rate','open_to_merge_p50','open_to_merge_p90','first_review_p50','lastreview_to_merge_p50','reviews_per_pr_p50','changes_total','commits_p50','commits_p90','bot_reviewed')})
# daily openings by kind
dk=collections.Counter((r["created"][:10],r["kind"]) for r in rows)
days=sorted({r["created"][:10] for r in rows})
print("day", "lease slice feat/fix docs/chore other")
for d in days: print(d, *[dk[(d,k)] for k in ("lease","slice","feat/fix","docs/chore","other")])
