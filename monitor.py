"""Read-only checks. No signing keys, balances or identifiers in reports."""
import hashlib
import hmac
import json
import os
import re
import urllib.request

REPO = "hopthucuahelen-code/open-task-checks"
OWNER = REPO.split("/")[0]
SOL_USDC = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
ETH_USDC = "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None

def request(url, payload=None, token=None, method=None):
    headers = {"Content-Type": "application/json", "User-Agent": "PublicTaskChecks/1.0"}
    if token:
        headers["Authorization"] = "Bearer " + token
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data, headers, method=method)
    with urllib.request.build_opener(NoRedirect).open(req, timeout=12) as r:
        return json.load(r)

def rpc(url, method, params):
    return request(url, dict(jsonrpc="2.0", id=1, method=method, params=params))["result"]

def ethereum(url, address):
    assert re.fullmatch("0x[0-9a-fA-F]{40}", address)
    eth = rpc(url, "eth_getBalance", [address, "finalized"])
    call = {"to": ETH_USDC, "data": "0x70a08231" + address[2:].rjust(64, "0")}
    usdc = rpc(url, "eth_call", [call, "finalized"])
    return int(eth, 16), int(usdc, 16)

def solana(url, address):
    assert re.fullmatch("[1-9A-HJ-NP-Za-km-z]{32,44}", address)
    opts = dict(commitment="finalized")
    sol = rpc(url, "getBalance", [address, opts])["value"]
    rows = rpc(url, "getTokenAccountsByOwner",
               [address, {"mint": SOL_USDC}, dict(opts, encoding="jsonParsed")])["value"]
    return int(sol), sum(int(row["account"]["data"]["parsed"]["info"]["tokenAmount"]["amount"]) for row in rows)

def github(path, data=None):
    return request("https://api.github.com/repos/"+REPO+path, data, os.environ["GH_TOKEN"])

def discord(test=False):
    url = os.environ["DISCORD_WEBHOOK"].strip()
    if not re.fullmatch(r"https://discord[.]com/api/webhooks/[0-9]+/[A-Za-z0-9_.-]+", url):
        raise ValueError("Invalid webhook")
    text = ("Kiểm tra kết nối thành công. Đây là tin thử, không phải thông báo tiền về."
            if test else "Phát hiện số dư dương mới. Hãy kiểm tra ví riêng để xác nhận nguồn tiền.")
    response = request(url + "?wait=true", {"content": text, "allowed_mentions": {"parse": []}})
    if not response.get("id"):
        raise RuntimeError("No delivery confirmation")

def notify(network, balances, api=github):
    if not any(balances):
        return "No positive balance"
    content = json.dumps([network, balances]).encode()
    tag = hmac.new(os.environ["CHECK_TAG"].encode(), content, hashlib.sha256).hexdigest()
    marker = "<!-- signal-"+tag+" -->"
    issues = api("/issues?state=all&creator=github-actions%5Bbot%5D&per_page=100")
    issue = next((i for i in issues if marker in (i.get("body") or "")), None)
    pending = "<!-- delivery-pending -->"
    enabled = bool(os.getenv("DISCORD_WEBHOOK"))
    if issue is None:
        body = ("@"+OWNER+" Phát hiện số dư dương khác lần đã ghi nhận. Hãy kiểm tra ví riêng. "
                "Đây chưa phải xác nhận tiền thưởng.\n\n"+marker)
        issue = api("/issues", dict(title="Có tín hiệu mới cần kiểm tra",
                    body=body+(pending if enabled else ""), assignees=[OWNER]))
        if not issue.get("number"):
            raise RuntimeError()
    elif pending not in issue["body"]:
        return "Already reported"
    if enabled:
        discord()
        github_update(issue["number"], issue["body"].replace(pending, ""))
    return "Notification created"

def github_update(number, body):
    url = "https://api.github.com/repos/"+REPO+"/issues/"+str(int(number))
    request(url, {"body":body}, os.environ["GH_TOKEN"], method="PATCH")

def main():
    failed = False
    for name, fn, urls in [
        ("ETH", ethereum, ["https://ethereum-rpc.publicnode.com", "https://eth.drpc.org"]),
        ("SOL", solana, ["https://api.mainnet-beta.solana.com", "https://solana-rpc.publicnode.com"])]:
        for url in urls:
            try:
                values = fn(url, os.environ[name+"_PUBLIC"].strip())
                break
            except Exception:
                continue
        else:
            print(name, "read failed")
            failed = True
            continue
        try:
            print(notify(name, values))
        except Exception:
            print("Notification check failed")
            failed = True
    if failed:
        raise SystemExit(1)

if __name__ == "__main__":
    main()

