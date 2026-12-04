import json, subprocess, sys, datetime as dt
repos=["rizzstack","workflow","hyvv","bundlebees","orbitdesktop","orbit-control-plane","uirizz"]
since=dt.datetime(2026,11,4,tzinfo=dt.timezone.utc)
def gh(path):
    out=subprocess.run(["gh","api","--paginate",path],capture_output=True,text=True)
    if out.returncode: sys.stderr.write(out.stderr); return []
    # paginate concatenates arrays
    txt=out.stdout.replace("][",",")
    return json.loads(txt)
allp={}
for r in repos:
    rows=[]
    page=1
    while True:
        out=subprocess.run(["gh","api",f"repos/mojomast/{r}/pulls?state=all&per_page=100&page={page}&sort=created&direction=desc"],capture_output=True,text=True)
        data=json.loads(out.stdout)
        if not data: break
        stop=False
        for p in data:
            c=dt.datetime.fromisoformat(p["created_at"].replace("Z","+00:00"))
            if c<since: stop=True; continue
            rows.append({k:p.get(k) for k in ("number","title","state","created_at","closed_at","merged_at","draft")}|{"user":p["user"]["login"],"head_ref":p["head"]["ref"],"merged_by":None})
        if stop or len(data)<100: break
        page+=1
    allp[r]=rows
    print(r,len(rows),file=sys.stderr)
json.dump(allp,open("evidence/prs_30d.json","w"),indent=1)
