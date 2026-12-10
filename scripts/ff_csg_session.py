#!/usr/bin/env python3
# ff_csg_session.py — sessao viva no contrato CSG (intent i120 / goal #3).
# Superficie onde o login ESTA vivo (fact #92/#94): api.freeflow.csg.com.br
#   1. POST /auth/v2/login {email,password,accountType:"app"}       -> par de tokens
#   2. POST /auth/refreshToken (Bearer=refreshToken, corpo {})      -> par renovado (spec fact #97)
#   3. decode dos JWTs em base64 puro (claims, accountType, scope user vs staff)
#   4. POST /auth/v2/login accountType:"dashboard"                  -> realm staff? (comparacao)
#   5. GET /auth/profile com o access token                         -> roles reais
# Saidas: ff_csg_session/session.json + ff_csg_session/history.log (linhas cruas).
# Rate: ~1 req/s.
import json, re, time, base64, os, urllib.request, urllib.error, ssl

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

BASE = "https://api.freeflow.csg.com.br"
# credencial do scout (conta de teste propria, usada pelo wall_scout desde i66)
EMAIL = "csgff91@euploading.com"
PW = "CsgFf91!K7qZ"
TS = int(time.time())
OUTDIR = "ff_csg_session"

def req(url, data=None, hdr=None, method=None, timeout=25):
    h = {"User-Agent": "ff-csg-session/1.0", "Accept": "application/json"}
    h.update(hdr or {})
    body = None
    if data is not None:
        h["Content-Type"] = "application/json"
        body = json.dumps(data).encode()
    r = urllib.request.Request(url, data=body, headers=h, method=method)
    try:
        with urllib.request.urlopen(r, timeout=timeout, context=CTX) as resp:
            return resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        try:
            return e.code, e.read().decode("utf-8", "replace")
        except Exception:
            return e.code, ""
    except Exception as e:
        return "EXC", repr(e)[:140]

def jl(b):
    try:
        return json.loads(b)
    except Exception:
        return None

def jwt_claims(tok):
    try:
        p = tok.split(".")[1]
        p += "=" * (-len(p) % 4)
        return json.loads(base64.urlsafe_b64decode(p))
    except Exception as e:
        return {"_err": repr(e)[:80]}

def brief(tok):
    if not tok:
        return None
    return {"len": len(tok), "claims": jwt_claims(tok)}

def main():
    os.makedirs(OUTDIR, exist_ok=True)
    out = {"ts": TS, "origin": "gh-actions", "script": "ff_csg_session/1.0",
           "base": BASE, "email": EMAIL, "steps": {}}
    logf = open(os.path.join(OUTDIR, "history.log"), "a")
    def log(s):
        line = "%s %s" % (time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), s)
        print(line); logf.write(line + "\n"); logf.flush()

    # ---- 1. login realm app ----
    s, x = req(BASE + "/auth/v2/login", {"email": EMAIL, "password": PW, "accountType": "app"})
    j = jl(x) or {}
    acc = j.get("accessToken") or ""
    ref = j.get("refreshToken") or ""
    out["steps"]["login_app"] = {"http": s, "tok_len": len(acc), "refresh_len": len(ref),
                                 "user": j.get("user"), "body": (x or "")[:600]}
    log("login_app -> %s tok_len=%d refresh_len=%d" % (s, len(acc), len(ref)))
    time.sleep(1.1)

    if not acc:
        out["verdict"] = "no-token"
        json.dump(out, open(os.path.join(OUTDIR, "session.json"), "w"), indent=1)
        log("sem token — encerrado")
        return
    out["steps"]["login_app"]["access_claims"] = jwt_claims(acc)
    out["steps"]["login_app"]["refresh_claims"] = jwt_claims(ref)

    # ---- 2. refresh: Bearer=refreshToken, corpo vazio (spec fact #97) ----
    s2, x2 = req(BASE + "/auth/refreshToken", {}, hdr={"Authorization": "Bearer " + ref}, method="POST")
    j2 = jl(x2) or {}
    acc2 = j2.get("accessToken") or ""
    ref2 = j2.get("refreshToken") or ""
    out["steps"]["refresh"] = {"http": s2, "tok_len": len(acc2), "refresh_len": len(ref2),
                               "user": j2.get("user"), "body": (x2 or "")[:600]}
    log("refresh -> %s tok_len=%d refresh_len=%d" % (s2, len(acc2), len(ref2)))
    if acc2:
        out["steps"]["refresh"]["access_claims"] = jwt_claims(acc2)
        out["steps"]["refresh"]["refresh_claims"] = jwt_claims(ref2)
    time.sleep(1.1)

    # controle negativo da spec: Bearer=accessToken deve dar 401
    s2b, x2b = req(BASE + "/auth/refreshToken", {}, hdr={"Authorization": "Bearer " + acc}, method="POST")
    out["steps"]["refresh_control_access_bearer"] = {"http": s2b, "body": (x2b or "")[:200]}
    log("refresh_control(access bearer) -> %s" % s2b)
    time.sleep(1.1)

    # ---- 3. scope user vs staff: login realm dashboard ----
    s3, x3 = req(BASE + "/auth/v2/login", {"email": EMAIL, "password": PW, "accountType": "dashboard"})
    j3 = jl(x3) or {}
    acc3 = j3.get("accessToken") or ""
    out["steps"]["login_dashboard"] = {"http": s3, "tok_len": len(acc3),
                                       "user": j3.get("user"), "body": (x3 or "")[:400]}
    log("login_dashboard -> %s tok_len=%d" % (s3, len(acc3)))
    if acc3:
        out["steps"]["login_dashboard"]["access_claims"] = jwt_claims(acc3)
    time.sleep(1.1)

    # ---- 4. profile com o token de app (roles) ----
    s4, x4 = req(BASE + "/auth/profile", hdr={"Authorization": "Bearer " + acc})
    out["steps"]["profile"] = {"http": s4, "body": (x4 or "")[:800]}
    log("profile -> %s" % s4)

    # ---- 5. profile com o token renovado (prova o par novo ao vivo) ----
    if acc2:
        time.sleep(1.1)
        s5, x5 = req(BASE + "/auth/profile", hdr={"Authorization": "Bearer " + acc2})
        out["steps"]["profile_refreshed"] = {"http": s5, "body": (x5 or "")[:400]}
        log("profile_refreshed -> %s" % s5)

    ok = (s == 200 and s2 == 201)
    out["verdict"] = "session-proven" if ok else "chain-incomplete"
    json.dump(out, open(os.path.join(OUTDIR, "session.json"), "w"), indent=1)
    log("verdict=%s" % out["verdict"])

if __name__ == "__main__":
    main()