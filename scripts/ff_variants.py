#!/usr/bin/env python3
"""ff_variants.py — intent i112: dissection of the nginx 403 on api.rotaverdegoias.com.br
+ variant matrix searching for ANY 200 + contract test of /portal/commons-wsapi/user/user-app-login
on api.freeflow.csg.com.br (and eprfreeflow). Results -> ff_variants/variants.json + history.log."""
import json, time, ssl, socket, subprocess, shutil
import http.client
import datetime

ROT = "api.rotaverdegoias.com.br"
EPR = "api.eprfreeflow.com.br"
CSG = "api.freeflow.csg.com.br"
EB = "rotaverde.sa-east-1.elasticbeanstalk.com"
PORTAL = "https://pedagioeletronico.rotaverdegoias.com.br"
P_UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
LOGIN_PATH = "/portal/commons-wsapi/user/user-app-login?recaptcha=&browserId=ff-variants"

def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

def conn_for(host, sni=None, host_header=None):
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    c = http.client.HTTPSConnection(host, 443, context=ctx, timeout=25)
    if sni:
        raw = socket.create_connection((host, 443), timeout=25)
        c.sock = ctx.wrap_socket(raw, server_hostname=sni)
    return c, host_header

def req(name, host, method, path, headers=None, body=None, sni=None, host_header=None):
    rec = {"name": name, "ts": now(), "host": host, "method": method, "path": path}
    try:
        c, hh = conn_for(host, sni, host_header)
        hdrs = {"Host": host_header or host, "User-Agent": "ff-variants/1.0",
                "Accept": "*/*", "Connection": "close"}
        if headers:
            hdrs.update(headers)
        data = body.encode() if body else None
        if data and "Content-Type" not in hdrs:
            hdrs["Content-Type"] = "application/json"
        c.request(method, path, body=data, headers=hdrs)
        r = c.getresponse()
        raw = r.read(4000)
        rec["status"] = r.status
        rec["reason"] = r.reason
        rec["headers"] = {k.lower(): v for k, v in r.getheaders()}
        rec["body_head"] = raw[:800].decode("utf-8", "replace")
        rec["error"] = None
    except Exception as e:
        rec["status"] = None
        rec["error"] = f"{type(e).__name__}: {e}"
    time.sleep(1.0)
    print(f"{rec['ts']} {name} {host} {method} {path} -> {rec['status'] or rec['error']}", flush=True)
    return rec

def main():
    out = []
    portal_hdrs = {"Origin": PORTAL, "Referer": PORTAL + "/", "User-Agent": P_UA}
    json_body = json.dumps({"email": "rvg.i112.variants@mailinator.com",
                            "password": "Variants112!"})
    # (A) 403 dissection — full headers + verbatim body
    out.append(req("rot_GET_root_baseline", ROT, "GET", "/"))
    out.append(req("rot_GET_health", ROT, "GET", "/health"))
    out.append(req("rot_GET_searchstates", ROT, "GET",
                   "/portal/commons-wsapi/user/search-states"))
    # (B) variant matrix — find ANY 200
    out.append(req("rot_POST_login_plain", ROT, "POST", LOGIN_PATH, body=json_body))
    out.append(req("rot_POST_login_portal_hdrs", ROT, "POST", LOGIN_PATH,
                   headers=portal_hdrs, body=json_body))
    out.append(req("rot_GET_root_portal_hdrs", ROT, "GET", "/", headers=portal_hdrs))
    out.append(req("rot_GET_root_sni_eb", ROT, "GET", "/", sni=EB))
    out.append(req("rot_GET_root_host_eb", ROT, "GET", "/", host_header=EB))
    out.append(req("rot_POST_login_accept_html", ROT, "POST", LOGIN_PATH,
                   headers={"Accept": "text/html", "User-Agent": P_UA}, body=json_body))
    # HTTP/2 via curl if present
    h2 = {"name": "rot_GET_root_http2_curl", "ts": now(), "host": ROT,
          "method": "GET", "path": "/"}
    if shutil.which("curl"):
        try:
            p = subprocess.run(["curl", "-s", "--http2", "-k", "-o", "/dev/null",
                                "-w", "%{http_version} %{http_code} %{size_download}",
                                "--max-time", "25", f"https://{ROT}/"],
                               capture_output=True, text=True, timeout=30)
            h2["curl_out"] = p.stdout.strip()
            h2["status"] = int(p.stdout.strip().split()[-1]) if p.stdout.strip() else None
            h2["error"] = p.stderr.strip()[:300] if p.returncode else None
        except Exception as e:
            h2["error"] = f"{type(e).__name__}: {e}"
    else:
        h2["error"] = "curl absent"
    time.sleep(1.0)
    print(f"{h2['ts']} {h2['name']} -> {h2.get('status') or h2.get('error')}", flush=True)
    out.append(h2)
    # (C) sibling bases: same exact contract
    out.append(req("epr_GET_root", EPR, "GET", "/"))
    out.append(req("epr_POST_login", EPR, "POST", LOGIN_PATH, body=json_body))
    out.append(req("csg_GET_searchstates_control", CSG, "GET",
                   "/portal/commons-wsapi/user/search-states"))
    out.append(req("csg_POST_login_contract", CSG, "POST", LOGIN_PATH, body=json_body))
    out.append(req("csg_GET_root", CSG, "GET", "/"))

    codes = {}
    for r in out:
        k = str(r.get("status"))
        codes[k] = codes.get(k, 0) + 1
    summary = {"ts": now(), "total_requests": len(out), "status_counts": codes,
               "any_200": [r["name"] for r in out if r.get("status") == 200],
               "results": out}
    with open("ff_variants/variants.json", "w") as f:
        json.dump(summary, f, indent=1)
    with open("ff_variants/history.log", "a") as f:
        f.write(f"{summary['ts']} variants total={len(out)} codes={codes} "
                f"any200={summary['any_200']}\n")
    print(f"FIM verdict={'any-200' if summary['any_200'] else 'no-200'} codes={codes}",
          flush=True)

if __name__ == "__main__":
    import os
    os.makedirs("ff_variants", exist_ok=True)
    main()