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
    common = "is:issue is:open no:assignee comments:<6 created:>"+since+" -label:security -repo:zhangjiayang6835-cyber/bounty-plaza -repo:digitopia376-sketch/bounty-board -repo:Bx1-dev/bounty-board"
    hits = {}
    for phrase in (" bounty in:title", " label:bounty", " USDC in:title,body documentation"):
        url = "https://api.github.com/search/issues?per_page=100&sort=created&q="
        data = fetch(url+urllib.parse.quote(common+phrase))
        hits.update({item["html_url"]:item for item in data["items"]})
    rows = []
    seen = set()
    for item in hits.values():
        project = item["repository_url"]
        if project in seen or not usable(item):
            continue
        if re.search("(?i)bounty-board|bounty-plaza|bounty-bot|bountyscout|bounty-watch",item["html_url"]):
            continue
        if re.search(r"(?i)deposit required|buy tokens|connect your wallet|private key|seed phrase|stake required|fee required|only for students|unpaid|bot.trap|CTF|bounty alert",item["title"]+" "+(item.get("body") or "")):
            continue
        rows.append((item["title"],item["html_url"]))
        seen.add(project)
    return f"{len(hits)} distinct issues checked, {len(rows)} possible projects. Verify AI rules, deadline and funding.", rows[:8]

def draft(title):
    """Prepare a private-review outline without making a commitment."""
    if re.search(r"(?i)docs?|guide|faq|translation|readme",title):
        return "Compare the source at a pinned revision, check links and examples, and deliver an annotated diff with verification steps."
    if re.search(r"(?i)csv|json|dataset|data quality|validation",title):
        return "Use synthetic records, pin expected outputs for blank and duplicate fields, and include a reproducible offline test."
    if re.search(r"(?i)bug|fix|regression|test|support|feature",title):
        return "Reproduce on the target revision, isolate a minimal change, and supply a regression test with before and after results."
    return "Confirm the acceptance criteria and provide a reproducible example with a short limitations note."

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
                if name!="Make.fun desk":
                    lines.append("  - Draft for review only. Is this still funded and open to AI-assisted work? Proposed approach: "+draft(title))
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
