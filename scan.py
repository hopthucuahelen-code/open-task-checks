"""Public opportunity triage. Never executes listing text or sends applications."""
import datetime as dt
import html
import json
import os
import re
import urllib.parse
import urllib.request

def fetch(url, as_json=True):
    req = urllib.request.Request(url, headers={"User-Agent":"OpenTaskChecks/1.0"})
    with urllib.request.urlopen(req, timeout=12) as response:
        data = response.read(8000000).decode()
    return json.loads(data) if as_json else data

def usable(issue):
    text = issue["title"] + " " + (issue.get("body") or "")
    return (issue.get("author_association") in {"OWNER","MEMBER","COLLABORATOR"}
            and not issue.get("assignees") and issue.get("state") == "open"
            and re.search(r"(?i)(?:\$\s*[1-9]\d*|[1-9]\d*\s*USDC?\b)",text)
            and not re.search(r"(?i)compensation.{0,8}none|no AI|AI.{0,10}prohibited|no reward|phishing|exploit|vulnerability|security audit|bounty (claim|proposal)|not funded|reward.{0,8}TBD",text)
            and re.fullmatch(r"https://github\.com/[\w.-]+/[\w.-]+/issues/[0-9]+",issue["html_url"]))

def github():
    since = (dt.date.today()-dt.timedelta(days=30)).isoformat()
    query = "is:issue is:open no:assignee comments:<6 created:>"+since+" bounty in:title,body -label:security"
    data = fetch("https://api.github.com/search/issues?per_page=100&sort=created&q="+urllib.parse.quote(query))
    rows = []
    for item in data["items"]:
        if usable(item) and not re.search("(?i)bounty-board|bounty-plaza|bounty-bot|bountyscout|bounty-watch",item["html_url"]):
            rows.append((item["title"],item["html_url"]))
    return f'{len(data["items"])} checked, {len(rows)} possible leads. Verify AI rules, deadline and funding.', rows[:8]

def molt():
    page=fetch("https://moltjobs.io/open-jobs",False)
    cards=re.findall(r'href="(/open-jobs/[a-f0-9-]{36})">([^<>]+)</a></h3>(.*?)View Details',page,re.S)
    if not cards:
        raise ValueError("Markup changed")
    rows=[]
    for path,title,body in cards:
        text=" ".join(re.sub("<[^>]+>"," ",body).split())
        if re.search(r"\bUSDC (?:Escrow funded|Deposit confirmed|Funded)\b",text,re.I):
            rows.append((html.unescape(title),"https://moltjobs.io"+path))
    return f"{len(cards)} cards checked, {len(rows)} with a positive funding label. Reverify before work.",rows[:8]

def desk():
    root="https://make.fun/api/"
    slugs=[i.get("epoch_slug") for i in fetch(root+"desk/campaigns")["campaigns"]]
    rows=[]
    for slug in slugs:
        if not slug or not re.fullmatch("[a-z0-9-]+",slug):
            continue
        url=root+"competitions/"+slug
        c=fetch(url)
        if not c.get("acceptingSubmissions") or "entryFeeUsd" not in c or c["entryFeeUsd"] not in [None,0,"0","0.00"]:
            continue
        if dt.datetime.fromisoformat(c["deadline"].replace("Z","+00:00")) <= dt.datetime.now(dt.timezone.utc):
            continue
        req=fetch(url+"/requirements")
        if req.get("deliverables") and not any(x.get("required") and re.search("bundle|recording|transcript",x["name"],re.I) for x in req["deliverables"]):
            rows.append((c["title"],"https://make.fun/bounty/"+slug))
    return f"{len(slugs)} campaigns, {len(rows)} potential no-fee contests without mandatory logs. Prizes are conditional.",rows

def report():
    lines=["# Public task checks",dt.datetime.now(dt.timezone.utc).isoformat(),"","Discovery only. No offer, assignment or payment is verified."]
    passed=0
    for name,fn in [("GitHub",github),("MoltJobs",molt),("Make.fun desk",desk)]:
        lines.extend(["","## "+name])
        try:
            info,items=fn()
            lines.append(info)
            for title,url in items:
                label=re.sub(r"[^\w .,+:()-]"," ",title[:110])
                lines.append(f"- [{label}]({url})")
            passed+=1
        except Exception as exc:
            lines.append("Source unavailable: "+type(exc).__name__+" "+str(getattr(exc,"code","")))
    result="\n".join(lines)
    print(result)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"],"a",encoding="utf8") as f:
            f.write(result+"\n")
    if not passed:
        raise SystemExit(1)
if __name__=="__main__":
    report()
