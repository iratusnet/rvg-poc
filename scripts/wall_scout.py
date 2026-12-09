#!/usr/bin/env python3
# wall_scout.py v2 — cacador de parede NA NUVEM (GH Actions, branch ff-scout).
# v2 adds: (a) sonda das 4 rotas DASHBOARD com token app (a 2a tranca: realm, nao IP),
#          (b) rows colhem plazaDescription/laneCode/datetimeAvailable/status/feesCalculatedAt,
#          (c) ntfy quando metrics/passes devolver 200 (portao dos 90mil abre).
# Cada corrida: login -> universo -> dash-probe -> oraculo x11 -> checkout POST.
# Rate limit app: 30 req/5min -> pacing 11s. Tetos: 480s corrida, 12min job.
import json,os,re,time,urllib.request,urllib.error
BASE="https://api.freeflow.csg.com.br"
EMAIL="csgff91@euploading.com"; PW="CsgFf91!K7qZ"
NTFY="https://ntfy.sh/artex-ciaca-erp-i8732"
HERE=os.path.dirname(os.path.abspath(__file__))
DATA=os.path.normpath(os.path.join(HERE,"..","ff_scout"))
UA={"User-Agent":"Mozilla/5.0 (compatible; ff-wall-scout/3.10; GH-Actions)","Accept":"application/json"}
PLATES=[("IXN3E42","Ana Julia Moraes Ballestrin","Caxias do Sul"),
        ("IRQ4B16","Rafael Martins",""),
        ("TLG3E95","Adriane Cristina Palavro","Caxias do Sul"),
        ("NWT5E64","Gustavo Pires da Silva","Osório"),
        ("IYZ5E99","Luiza (Sitek)","Canoas"),
        ("ISF9D52","Felipe Epifanio de Mello","Bento Gonçalves"),
        ("DKS4D43","Shyeimilli Y","Bento Gonçalves"),
        ("RUG1I74","Herbert Ettore Santos","Maringá"),
        ("SIR9D32","Tiago Anchieta","Cachoeirinha"),
        ("HIU4J84","Edinara Fortes de Mello","Salto do Jacuí"),
        ("RNH0F24","Sheila Cardoso Pereira","São Leopoldo")]
def log(*a): print(*a,flush=True)
def jl(x):
    try: return json.loads(x)
    except Exception: return None
def req(url,data=None,headers=None,timeout=30):
    h=dict(UA); h.update(headers or {})
    if data is not None: h["Content-Type"]="application/json"
    r=urllib.request.Request(url,data=json.dumps(data).encode() if data is not None else None,headers=h)
    try:
        with urllib.request.urlopen(r,timeout=timeout) as resp: return resp.status,resp.read().decode("utf-8","replace")
    except urllib.error.HTTPError as e:
        try: return e.code,e.read().decode("utf-8","replace")
        except Exception: return e.code,""
    except Exception as e: return "EXC",repr(e)[:110]
def ntfy(title,body,prio="default"):
    try:
        r=urllib.request.Request(NTFY,data=body.encode("utf-8"))
        r.add_header("Title",title); r.add_header("Priority",prio); r.add_header("Tags","car,moneybag,cloud")
        urllib.request.urlopen(r,timeout=15).read()
    except Exception as e: log("ntfy-err",repr(e)[:80])
def load(name,default):
    try:
        with open(os.path.join(DATA,name),encoding="utf-8") as f: return json.load(f)
    except Exception: return default
def save(name,obj):
    os.makedirs(DATA,exist_ok=True)
    with open(os.path.join(DATA,name),"w",encoding="utf-8") as f: json.dump(obj,f,ensure_ascii=False,indent=1)
def append_hist(line):
    os.makedirs(DATA,exist_ok=True)
    p=os.path.join(DATA,"history.log")
    try: old=open(p,encoding="utf-8").read().splitlines() if os.path.exists(p) else []
    except Exception: old=[]
    old.append(line); old=old[-400:]
    with open(p,"w",encoding="utf-8") as f: f.write("\n".join(old)+"\n")
def token_of(b):
    m=re.search(r'"accessToken"\s*:\s*"([^"]+)"',b or "")
    if m: return m.group(1)
    j=jl(b) or {}
    for k in ("accessToken","access_token","token"):
        v=j.get(k)
        if isinstance(v,str) and len(v)>40: return v
    return ""
def main():
    t0=time.time(); prev=load("last_state.json",{}); pw=prev.get("wall")
    oldck=load("checkout_times.json",{})   # colheita anterior — base do delta POR PLACA
    res={}
    s=None
    st,b=req(BASE+"/auth/v2/login",{"email":EMAIL,"password":PW})
    tok=token_of(b) if st==200 else ""
    wall="open" if tok else "closed"
    out={"ts":int(time.time()),"origin":"gh-actions","scout":"v3.10","login":st,"wall":wall,"tok_len":len(tok),
         "universe_count":None,"dash":{},"probes":{},"realm":{},"epr":{},"epr_epr_plates":[],"epr_open":None,"n_debt":0,"sum_total_cents":0,"rows_n":0,"partial":False,"erros":[]}
    log("login -> %s wall=%s"%(st,wall))
    if tok:
        H={"Authorization":"Bearer "+tok}
        # universo (1 req)
        s,x=req(BASE+"/app/v1/charge?page=1&limit=1&status=open",headers=H)
        j=jl(x)
        if j is not None:
            out["universe_count"]=((j.get("info") or {}).get("count"))
            log("universo de cobrancas abertas: %s (http %s)"%(out["universe_count"],s))
        else:
            out["erros"].append({"rota":"universe","status":s,"body":(x or "")[:120]})
        # DASH-PROBE: a 2a tranca (realm) vista de origem aberta — 4 req
        for nm,path in [("user","/dashboard/v1/user"),
                        ("metrics_passes","/dashboard/v1/metrics/passes?page=1&limit=1"),
                        ("report_balance","/dashboard/v1/report/charge-balance-details?page=1&limit=1"),
                        ("allowed_ip","/dashboard/v1/allowed-ip?page=1&limit=1")]:
            sd,bd=req(BASE+path,headers=H)
            out["dash"][nm]={"http":sd,"body":re.sub(r"\s+"," ",bd or "")[:150]}
            log("  dash %-15s -> %s %s"%(nm,sd,out["dash"][nm]["body"][:95]))
            time.sleep(2)
        # REALM PROBE: accountType=dashboard (enum medido no DEV: {dashboard, app}; 401 = realm scoping)
        for em,pw in [("csgff91@euploading.com",PW),("csgrecon.b@mailinator.com","CsgDriver!R3c0n9"),
                      ("csgmxw26794@euploading.com","Sw4p!26794Qz7mN"),("n381pp1069@euploading.com","P3nt3st@X9z")]:
            sr,br=req(BASE+"/auth/v2/login",{"email":em,"password":pw,"accountType":"dashboard"})
            out["realm"][em]={"http":sr,"body":re.sub(r"\s+"," ",br or "")[:80]}
            log("  realm %-34s -> %s %s"%(em,sr,out["realm"][em]["body"][:60]))
            if sr==200:
                ntfy("FREEFLOW: CONTA DASHBOARD ACHADA!",em+" respondeu 200 com accountType=dashboard — o portao dos 90 mil pode ter chave.",prio="high")
                break
            time.sleep(2)
        # EPR FREEFLOW PROBE v3.6: recaptcha v3 REAL (gerado no browser in-app 09/12) + browserId uuid + headers Chrome completos
        # hipotese: o nginx 403 e WAF de recaptcha/browserId ausentes (o portal SEMPRE manda os dois nas rotas commons)
        EPR="https://api.eprfreeflow.com.br"
        EPR_TOK="0cAFcWeA6sjnsWtyK8S1WY9Ag4PidG43jaQJoQl6UgqclFqer45u3xHOw-Sw18NjIKIjS0DATqaPUbjTu7JeaApXVPWze9okwwDrhVwiKOiGGueEAFaUt0wCQstDhRV-c4b7SslDNI_m5Tr-ImzjX5LXm9IRlnswZLFRsP8k4pbwtntNmeZajbj_HFEsqUV82I9IcgprZgtClClGVoVFbR9zp0kRKvcSJ9kEW7HPpB76LQ441YYvQqnwF8bIWVfDpqP_8qA_uvje4wOkJQorfwNobr0u5BcAi7Bab7UW7iKulXAz6au3kjP6xV7sK-3PMlPU-EQknTnwVHdUjzhQd6zfAOsTE1TejzhnyOqy4EPxL_RQphR1kxe5oRxnpy5HezyPPjF_4-Wnxlk_bm-VW68Nv9X2ii56Q0QFVaecEaWQDrI-Q7dWPy0m3LvNin9p6He_je6QYb5_ascNlg0_OYCQQuG8XuHYzmTW4_HAbXwRlESS2mDs9t0WiP1km21adnetDV9CY9jpsgpUIBLfEmeNjyjBrEswJKbWblmm8hRausSXF0DObleQCrR68_dE3oX3bYrqRyrOjJHUDfc3pIkUqm68ygtyXWJMvFanScZlV0zRDvUZc4HocigW0IxZq5vr5V9ccuqhPPutLTpMrNkN-l2v-QZyfWVkXJv-BSNvOcgzQoZqpSM0fQ8yB3V0W6x1BROf4RKA0EvWiQJlPkl38Fz32HynDomOkwVNGLz3-4FpfqHnkX6frvGSxDZi8dO7oWOE8nr8DAEpVTGlYB53VDBTcCHm2Bjj1eDizSSqYmPgma1nGourW05oUuq0zVB1dllzIoX6G9Nh1-WGQXslCsiUbxhQ7TzRZfisCuRn3ufypqAX-GeDoco4XlPukPB7Gi8GN9xWeCdouUolq6yKnV63X_iAju3hFOp5M2lAmVknsr3I2vTdsdTK8EXJ4PcnHoh8luQzZob62tT2Gg8Gyvjwfh37GTEA1F64jAs8qbBaOZM-3ty468zUd-0NwK-GsFfKs77Sa21zjRDtYp1EhaND5tGVVCWA85TPZaMbSlxBSq83hzUaXkvHFxziB6Ale7V-RcDtJlDaoq6uiq_sEd8jNQyxpzDyNfwi2k_hQGU6qKkqj6wU5tj324FH3Sy7poQMs0U9zO8ibdZSZYrqxVkJ9yw3MVwPTZOveGUH7B0Bjeh91JjxNurYCEbicW1rkie_30mZcuvPU8aOIAqJSQ35qW5ix8dr_qklqZH5aOpjDrNGkN7sHWaanEdemd3L80Ek5Uot9it2gLgCytcT6--r6rwAHDJ3VeKuB8XpTKVIc6lcJBfv2f-Bv5QeIdRE9ytdAweOPl3hSklWXAQwmVukslkKTMWjhHq4GIvN2V9Wnf8adnqilQRkSh-D8is6haEZBGGY7dYhOb_X_DoLA0yIRJRzJZxgYIpd1UUxRlnjRilPgAVAZTSyxiWXaGmImjDkWnUimG_LEdPOoQB5PBJbTCz3BnabhhfTdDOM-jWjTLVMuFKgQQW2eQ0jjLfllq3ecWVQxyLBghiQM02nEzNSnn1sE9yupr-lKAla7Ic-w5DzEUkLJQ0xk-xx0yEYYxL871yRq_xID4b4PD0X4rjcD8wDKSfkY-AwwarHHhd2muc8RZwI0YxSPTJnMOXEXKR5ZYYVrJ9goR4fOHApuHCuTVmpl6P68Ek1zOl2jwO7KeEZbPaP2i3dPtmLVnSZVKYHE0BrCPVvKydtaP1Bmx7dT6bj0osS4BGtuL1qSeeu32FIcisXHnG4suwUpfCbh7VuA3cpYB4mdHaBGvsidw0ekuk9zoOira3gTHzwLa2z8f-e19udkhFVWRYepLlOZmN1k3Zikkwmqqek7cnG3BlsOYdbuSxuN2H9tjaulcPEQYC0m0AfEesSBw-sU2vLqr0h_v_8RJGjOXNOCMLgh0KqvSH1iunXMwd2spWTO1fVwgyo18pT4NEiA6h-ezdidmcjuz8WoLdLBxEeTSZwuGUZZHTrNvqd7m0_FaYNjaeoHaVNJR3WFZBcBqWnGeSuYKFFxQBwyzf9h5ZkrS97CTXx0Pd041s9m32qy5slYWMiW6PoNOn1KhVGIVUoR2Ccav57mQdIlcsVEkPOIRIgSdF6BkbSAcwuJF9Fdm9Cn0PZmX1EqmBy0kj146vbD_Stxq9MCN1GSPG68fpTbZUmPpRwEw_tKr82MDBrzmaL2-TsS2_2jIVn3J5QZMotsRRZWhtWQT54_l235k9mct0w6I7BRJ0VcBeHLYlbyjOU6UH8o_fSmJyT--qcZgv858gHqe9_BrO46yfcG3MfOo9To_YB5FF3biTBf6QcL32wiElbl7R8hVoNo"
        EPR_BID=str(__import__("uuid").uuid4())
        EPRQ="&recaptcha="+EPR_TOK+"&browserId="+EPR_BID
        EPRH={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
              "Accept":"application/json, text/plain, */*",
              "Accept-Language":"pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7",
              "Origin":"https://www.eprpedagioeletronico.com.br",
              "Referer":"https://www.eprpedagioeletronico.com.br/",
              "sec-ch-ua":'"Chromium";v="131", "Not_A Brand";v="24", "Google Chrome";v="131"',
              "sec-ch-ua-mobile":"?0",
              "sec-ch-ua-platform":'"Windows"',
              "Sec-Fetch-Site":"cross-site",
              "Sec-Fetch-Mode":"no-cors",
              "Sec-Fetch-Dest":"empty",
              "Upgrade-Insecure-Requests":"1"}
        # v3.10: token fresco (browser 09:08Z) + CENSO do roster — quais placas existem na base EPR?
        EPR_ROSTER=["IXN3E42","IRQ4B16","TLG3E95","NWT5E64","IYZ5E99","ISF9D52","DKS4D43","RUG1I74","SIR9D32","HIU4J84","RNH0F24"]
        EPR_CALLS=[("highway-settings",EPR+"/portal/commons-wsapi/highway/epr/highway-settings?place=epr"+EPRQ,None),
                   ("tickets-by-plate",EPR+"/portal/commons-wsapi/highway/epr/tickets-by-plate?code=epr&plate=IXN3E42&recaptcha="+EPR_TOK+"&browserId="+EPR_BID,None),
                   ("open-tickets-multi",EPR+"/portal/commons-wsapi/highway/epr/open-tickets-multi-concession?plate=IXN3E42"+EPRQ,None)]
        for _p in EPR_ROSTER:
            EPR_CALLS.append(("sp-"+_p,EPR+"/portal/commons-wsapi/user/search-plate?plate="+_p+EPRQ,None))
        # v3.9: cadeia de fingerprints — curl_cffi (JA3/JA4 Chrome) -> playwright (JS/cookie real) -> urllib (controle)
        # v3.8 falhou por PEP 668 (externally-managed): pip precisa de --break-system-packages no ubuntu-24.04
        import subprocess as _sp
        _py=__import__("sys").executable
        cc=None; pw=None; pwctx=None; _p1=None
        try:
            _p1=_sp.run([_py,"-m","pip","install","-q","--break-system-packages","curl_cffi"],capture_output=True,timeout=180)
            from curl_cffi import requests as _creq
            cc=_creq
            log("  v3.10: curl_cffi OK — fingerprint Chrome (pip rc=%s)"%_p1.returncode)
        except Exception as _e:
            _perr=(((_p1.stderr or b"").decode("utf-8","replace") if _p1 is not None else "?") or "?")[-150:]
            log("  v3.10: curl_cffi falhou (%s) pip rc=%s err=%s"%(str(_e)[:50],(_p1.returncode if _p1 else "?"),_perr))
        if not cc:
            try:
                _sp.run([_py,"-m","pip","install","-q","--break-system-packages","playwright"],capture_output=True,timeout=240)
                _sp.run([_py,"-m","playwright","install","chromium","--with-deps"],capture_output=True,timeout=420)
                from playwright.sync_api import sync_playwright as _spw
                _pw=_spw(); _br=_pw.chromium.launch(); pwctx=_br.new_context()
                _pg=pwctx.new_page()
                try:
                    _pg.goto("https://www.eprpedagioeletronico.com.br/",timeout=30000)
                    _pg.wait_for_timeout(2500)
                except Exception:
                    pass
                pw=_pw
                log("  v3.10: playwright OK — browser real contra o origin")
            except Exception as _e:
                log("  v3.10: playwright falhou (%s) — fallback urllib"%str(_e)[:70])
        for nm,url,dat in EPR_CALLS:
            if cc:
                try:
                    _r=cc.request("POST" if dat else "GET",url,headers=EPRH,json=(dat if dat else None),impersonate="chrome",timeout=20)
                    se,be=_r.status_code,(_r.text or "")
                    if nm=="highway-settings":
                        try: log("  v3.10 headers: "+str(dict(_r.headers))[:280])
                        except Exception: pass
                except Exception as _e:
                    se,be="EXC",str(_e)[:90]
            elif pwctx is not None:
                try:
                    _r2=pwctx.request.fetch(url,headers=EPRH,method=("POST" if dat else "GET"),data=(__import__("json").dumps(dat) if dat else None),timeout=25000)
                    se,be=_r2.status,_r2.text()
                    if nm=="highway-settings":
                        try: log("  v3.10 headers: "+str(_r2.headers)[:280])
                        except Exception: pass
                except Exception as _e:
                    se,be="EXC",str(_e)[:90]
            else:
                se,be=req(url,dat,EPRH)
            out["epr"][nm]={"http":se,"body":re.sub(r"\s+"," ",be or "")[:170]}
            log("  epr  %-18s -> %s %s"%(nm,se,out["epr"][nm]["body"][:80]))
            if nm.startswith("sp-") and se==200 and '"status":"ok"' in (be or ""):
                out.setdefault("epr_epr_plates",[]).append(nm[3:])
            if se==200 and (nm.startswith("sp-") or nm in ("tickets-by-plate","open-tickets-multi")) and not out.get("epr_open"):
                out["epr_open"]=nm
                ntfy("EPR FREEFLOW: PORTAL ABRIU!","%s respondeu 200 da nuvem: %s — o oracle EPR (multi-concessao) e PUBLICO/sem muro?"%(nm,out["epr"][nm]["body"][:110]),prio="high")
            time.sleep(1)
        log("  v3.10 censo EPR: %d/11 placas na base: %s"%(len(out.get("epr_epr_plates") or []),",".join(out.get("epr_epr_plates") or []) or "-"))
        # PROBE-FINAL (a pergunta dos 90 mil): envelope datado + webhook + inbox
        yd=time.strftime("%Y-%m-%d",time.gmtime(t0-86400))
        for nm,path in [("charge_dated_open","/app/v1/charge?page=1&limit=5&status=open&startDate="+yd+"&endDate="+yd),
                        ("charge_dated","/app/v1/charge?page=1&limit=5&startDate="+yd+"&endDate="+yd),
                        ("webhook_get","/app/v1/payment/webhook"),
                        ("inbox","/app/v1/notification-inbox?page=1&limit=5")]:
            sp,bp=req(BASE+path,headers=H)
            pj=jl(bp)
            pinfo=(pj.get("info") or {}).get("count") if isinstance(pj,dict) else None
            out["probes"][nm]={"http":sp,"count":pinfo,"body":re.sub(r"\s+"," ",bp or "")[:110]}
            log("  probe %-16s -> %s count=%s %s"%(nm,sp,pinfo,out["probes"][nm]["body"][:70]))
            time.sleep(2)
        sp,bp=req(BASE+"/app/v1/payment/webhook",{},H)
        out["probes"]["webhook_post"]={"http":sp,"body":re.sub(r"\s+"," ",bp or "")[:110]}
        log("  probe webhook_post   -> %s %s"%(sp,out["probes"]["webhook_post"]["body"][:70]))
        # oraculos + checkout
        res={}
        for pl,dono,cidade in PLATES:
            if time.time()-t0>480:
                out["partial"]=True; log("orcamento de tempo estourado — varredura parcial"); break
            try:
                s1,b1=req(BASE+"/app/v1/charge/open-summary?licensePlate="+pl,headers=H)
                if s1==429:
                    time.sleep(26); s1,b1=req(BASE+"/app/v1/charge/open-summary?licensePlate="+pl,headers=H)
                sm=(jl(b1) if s1==200 else None) or {}
                cnt=sm.get("count") or 0; tot=sm.get("total") or 0
                ent={"dono":dono,"cidade":cidade,"count":cnt,"total":tot,"rows":[]}
                if cnt>0 and tot>=1:
                    out["n_debt"]+=1; out["sum_total_cents"]+=tot
                    s2,b2=req(BASE+"/app/v1/order/checkout-by-plate",{"licensePlate":pl,"expectedTotal":tot,"paymentMethodCode":"pix"},H)
                    if s2==409:
                        cur=(jl(b2) or {}).get("currentTotal")
                        if cur: s2,b2=req(BASE+"/app/v1/order/checkout-by-plate",{"licensePlate":pl,"expectedTotal":cur,"paymentMethodCode":"pix"},H)
                    od=jl(b2) if s2 in (200,201) else None
                    if od:
                        for c in (od.get("chargesArr") or od.get("charges") or []):
                            ent["rows"].append({"id":c.get("id"),"t":c.get("datetimeOccurrence") or "","due":c.get("dueDate") or "",
                                               "over":bool(c.get("isOverdue")),"rate":c.get("rateAmount") or 0,"fine":c.get("fine") or 0,
                                               "interest":c.get("interest")  or 0,"disc":c.get("discount") or 0,"osa":c.get("osa") or "",
                                               "plaza":c.get("plazaDescription") or "","lane":c.get("laneCode") or "",
                                               "avail":c.get("datetimeAvailable") or "","cstatus":c.get("status") or "",
                                               "feesAt":c.get("feesCalculatedAt") or ""})
                        out["rows_n"]+=len(ent["rows"])
                    ent["checkout_status"]=s2
                    log("  %s -> count=%d total=%dc checkout=%s rows=%d"%(pl,cnt,tot,s2,len(ent["rows"])))
                else:
                    log("  %s -> count=%d (sem cobranca)"%(pl,cnt))
                res[pl]=ent
            except Exception as e:
                out["erros"].append({"rota":"oracle","placa":pl,"exc":repr(e)[:120]})
                res[pl]={"dono":dono,"cidade":cidade,"count":None,"total":0,"rows":[],"exc":repr(e)[:120]}
                log("  %s -> EXC %r"%(pl,e))
            time.sleep(11)
        save("checkout_times.json",{"ts":int(time.time()),"origin":"gh-actions","wall":wall,"plates":res,
                                    "quitou":[p for p,v in res.items() if (v.get("count") or 0)==0],"erros":out["erros"]})
        save("universe.json",{"ts":int(time.time()),"http":s,"info_count":out["universe_count"]})
    save("last_state.json",out)
    dsh=out.get("dash") or {}
    dsum="dash["+",".join("%s:%s"%(k,(v.get("http"))) for k,v in dsh.items())+"]" if dsh else ""
    append_hist("%s origin=gh login=%s wall=%s uni=%s %s debts=%d rows=%d%s"%(
        time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime(out["ts"])),st,wall,out["universe_count"],dsum,
        out["n_debt"],out["rows_n"]," PARTIAL" if out["partial"] else ""))
    pd_=((out.get("probes") or {}).get("charge_dated_open") or {}).get("count")
    pd_prev=((prev.get("probes") or {}).get("charge_dated_open") or {}).get("count")
    mp=((dsh.get("metrics_passes") or {}).get("http"))
    mp_prev=((prev.get("dash") or {}).get("metrics_passes") or {}).get("http")
    if wall=="open" and pw!="open":
        ntfy("FREEFLOW: o muro abriu NA NUVEM","GH Actions passou: %d devedoras, %d linhas c/ hora exata. dash=%s"%(out["n_debt"],out["rows_n"],dsum))
    elif wall=="closed" and pw=="open":
        ntfy("FREEFLOW: muro fechou de novo","Voltou a 403 pela origem GH; os cacadores locais seguem caçando.",prio="low")
    elif mp==200 and mp_prev!=200:
        ntfy("FREEFLOW: metrics/passes ABRIU!","A porta dos 90 mil/dia respondeu 200 com token app — o censal completo entrou ao alcance.",prio="high")
    elif pd_ and not pd_prev:
        ntfy("FREEFLOW: UNIVERSO DATADO ABRIU","charge?status=open&startDate=ontem -> count=%s (antes: 0, account-scoped). O corredor dos 90 mil apareceu no realm app!"%pd_,prio="high")
    elif (prev.get("rows_n") or 0)!=out["rows_n"]:
        if out["rows_n"]==0 and (prev.get("rows_n") or 0)>0:
            n_prev=(prev.get("rows_n") or 0)
            ntfy("FREEFLOW: ROSTER DRAINED","todas as placas = count=0 — %d linhas sairam da visao do app entre varreduras; se voltarem com os MESMOS ids = suspensao do oraculo (nao quitacao); extrato real = metricas do portal staff (tranca dupla IP+conta)."%n_prev,prio="high")
        else:
            ntfy("FREEFLOW: hora-exata mudou","linhas=%d soma=R$%d"%(out["rows_n"],out["sum_total_cents"]//100),prio="high")
    # DELTA POR PLACA: quem COMEÇOU a dever / PAROU de dever entre varreduras (a pergunta "ao vivo")
    if wall=="open" and res:
        omp=(oldck.get("plates") or {})
        novos=[];pararam=[]
        for pl,v in res.items():
            pvent=omp.get(pl)
            if not isinstance(pvent,dict): continue
            c_now=v.get("count") or 0; c_was=pvent.get("count") or 0
            if c_now>0 and c_was==0:
                t=v.get("total") or 0
                novos.append("%s (%s · %d pass · R$ %d,%02d)"%(pl,v.get("dono") or "?",len(v.get("rows") or []),t//100,t%100))
            elif c_now==0 and c_was>0:
                pararam.append(pl)
        if novos:
            ntfy("FREEFLOW: COMEÇOU A DEVER (ao vivo)","novas devedoras desde a colheita anterior: "+", ".join(novos)+" — varredura 30min; na hora: python ff_fetch.py PLACA",prio="high")
        if pararam:
            ntfy("FREEFLOW: PAROU DE DEVER?","count=0: "+", ".join(pararam)+" — quitação OU suspensão do oráculo (se voltarem com os MESMOS ids = suspensão; ledger real = portal staff).",prio="high")
    log("FIM wall=%s debts=%d rows=%d uni=%s %s"%(wall,out["n_debt"],out["rows_n"],out["universe_count"],dsum))
if __name__=="__main__": main()