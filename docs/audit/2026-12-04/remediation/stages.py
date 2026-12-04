import json, subprocess, datetime as dt, concurrent.futures as cf, re
d=json.load(open('../evidence/prs_30d.json'))
P=lambda s: dt.datetime.fromisoformat(s.replace("Z","+00:00")) if s else None
lo=dt.datetime(2026,11,21,tzinfo=dt.timezone.utc); hi=dt.datetime(2026,12,4,tzinfo=dt.timezone.utc)
todo=[(r,p) for r,prs in d.items() for p in prs if lo<=P(p["created_at"])<hi]
def gh(path,jq):
    o=subprocess.run(["gh","api",path,"--jq",jq],capture_output=True,text=True); 
    return json.loads(o.stdout) if o.returncode==0 and o.stdout.strip() else None
def one(rp):
    r,p=rp; n=p["number"]
    det=gh(f"repos/mojomast/{r}/pulls/{n}","{base:.base.ref,commits:.commits,add:.additions,dele:.deletions,files:.changed_files,merged_by:.merged_by.login}")
    rv=gh(f"repos/mojomast/{r}/pulls/{n}/reviews?per_page=100","[.[]|{u:.user.login,t:.submitted_at,c:.commit_id,b:(.body[0:24])}]") or []
    return dict(repo=r,n=n,title=p["title"],created=p["created_at"],merged=p["merged_at"],closed=p["closed_at"],author=p["user"],**(det or {}),reviews=rv)
with cf.ThreadPoolExecutor(8) as ex: rows=list(ex.map(one,todo))
json.dump(rows,open('pr_stage_raw.json','w'),indent=1)
print(len(rows))
