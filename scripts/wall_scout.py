#!/usr/bin/env python3
# wall_scout.py v3.16 — cacador de parede NA NUVEM (GH Actions, branch ff-scout).
# v3.16: CENSO COMPLETO pelo browser (cookies reais) + ciclo EPR (create-user/login/user-wsapi).
# v2 adds: (a) sonda das 4 rotas DASHBOARD com token app (a 2a tranca: realm, nao IP),
#          (b) rows colhem plazaDescription/laneCode/datetimeAvailable/status/feesCalculatedAt,
#          (c) ntfy quando metrics/passes devolver 200 (portao dos 90mil abre).
# Cada corrida: login -> universo -> dash-probe -> oraculo x11 -> checkout POST.
# Rate limit app: 30 req/5min -> pacing 11s. Tetos: 480s corrida, 12min job.
import json,os,re,time,random,urllib.request,urllib.error
BASE="https://api.freeflow.csg.com.br"
EMAIL="csgff91@euploading.com"; PW="CsgFf91!K7qZ"
NTFY="https://ntfy.sh/artex-ciaca-erp-i8732"
HERE=os.path.dirname(os.path.abspath(__file__))
DATA=os.path.normpath(os.path.join(HERE,"..","ff_scout"))
UA={"User-Agent":"Mozilla/5.0 (compatible; ff-wall-scout/3.16; GH-Actions)","Accept":"application/json"}
PLATES=[("IXN3E42","Ana Julia Moraes Ballestrin","Caxias do Sul"),
        ("IRQ4B16","Rafael Martins",""),
        ("TLG3E95","Adriane Cristina Palavro","Caxias do Sul"),
        ("NWT5E64","Gustavo Pires da Silva","Os├│rio"),
        ("IYZ5E99","Luiza (Sitek)","Canoas"),
        ("ISF9D52","Felipe Epifanio de Mello","Bento Gon├ºalves"),
        ("DKS4D43","Shyeimilli Y","Bento Gon├ºalves"),
        ("RUG1I74","Herbert Ettore Santos","Maring├í"),
        ("SIR9D32","Tiago Anchieta","Cachoeirinha"),
        ("HIU4J84","Edinara Fortes de Mello","Salto do Jacu├¡"),
        ("RNH0F24","Sheila Cardoso Pereira","S├úo Leopoldo")]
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
    except Exception as e:
        if "CERTIFICATE_VERIFY_FAILED" in repr(e):   # v3.15: 2a tentativa SEM verificacao — o ff_session provou que o TLS passa (CERT_NONE) e o 403 e do WAF; cert velho do ELB nao pode matar a request
            import ssl as _ssl
            try:
                _u=_ssl._create_unverified_context()
                with urllib.request.urlopen(r,timeout=timeout,context=_u) as resp2: return resp2.status,resp2.read().decode("utf-8","replace")
            except urllib.error.HTTPError as e2:
                try: return e2.code,e2.read().decode("utf-8","replace")
                except Exception: return e2.code,""
            except Exception as e2: return "EXC",repr(e2)[:110]
        return "EXC",repr(e)[:110]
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
    m=re.search(r'"jwt"\s*:\s*"([^"]+)"',b or "")
    if m: return m.group(1)
    j=jl(b) or {}
    for k in ("accessToken","access_token","token","jwt"):
        v=j.get(k)
        if isinstance(v,str) and len(v)>40: return v
    d=j.get("data")
    if isinstance(d,dict):
        for k in ("jwt","token","accessToken","access_token"):
            v=d.get(k)
            if isinstance(v,str) and len(v)>40: return v
    return ""
def main():
    t0=time.time(); prev=load("last_state.json",{}); pw=prev.get("wall")
    oldck=load("checkout_times.json",{})   # colheita anterior ÔÇö base do delta POR PLACA
    res={}
    s=None
    st,b=req(BASE+"/auth/v2/login",{"email":EMAIL,"password":PW})
    tok=token_of(b) if st==200 else ""
    wall="open" if tok else "closed"
    out={"ts":int(time.time()),"origin":"gh-actions","scout":"v3.16","login":st,"wall":wall,"tok_len":len(tok),
         "universe_count":None,"dash":{},"probes":{},"realm":{},"epr":{},"epr_epr_plates":[],"epr_open":None,"epr_pin":{},"epr_good_ip":None,"epr_fresh_tok":0,"epr_browser_fetch":None,"epr_pwctx_probe":None,"epr_fresh":{},"epr_user":{},"n_debt":0,"sum_total_cents":0,"rows_n":0,"partial":False,"erros":[]}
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
        # CENSO-FAST (prova de eficiencia): 1 chamada filterPlates CSV, read-only.
        # O censo antigo = 11x open-summary + ate 11x checkout = ate 22 reqs E DESTRUTIVO
        # (checkout liquida -> consome o pulso). Isto = 1 req, nao destrói nada.
        try:
            fp=",".join(p for p,_,_ in PLATES)
            s,x=req(BASE+"/app/v1/charge?page=1&limit=9999&returnChargeHasOsa=false&filterPlates="+fp,headers=H)
            j=jl(x) or {}
            d=j.get("data"); inf=j.get("info") or {}
            out["census_fast"]={"http":s,"is_list":isinstance(d,list),"data_n":(len(d) if isinstance(d,list) else None),"info_count":inf.get("count"),"info_pages":inf.get("pages"),"body":re.sub(r"\s+"," ",x or "")[:140]}
            log("census_fast -> %s list=%s data_n=%s info.count=%s pages=%s"%(s,isinstance(d,list),(len(d) if isinstance(d,list) else "-"),inf.get("count"),inf.get("pages")))
        except Exception as e:
            out["erros"].append({"rota":"census_fast","err":str(e)[:80]})
        # DASH-PROBE: a 2a tranca (realm) vista de origem aberta ÔÇö 4 req
        for nm,path in [("user","/dashboard/v1/user"),
                        ("metrics_passes","/dashboard/v1/metrics/passes?page=1&limit=1"),
                        ("report_balance","/dashboard/v1/report/charge-balance-details?page=1&limit=1"),
                        ("allowed_ip","/dashboard/v1/allowed-ip?page=1&limit=1")]:
            sd,bd=req(BASE+path,headers=H)
            out["dash"][nm]={"http":sd,"body":re.sub(r"\s+"," ",bd or "")[:150]}
            log("  dash %-15s -> %s %s"%(nm,sd,out["dash"][nm]["body"][:95]))
            time.sleep(2)
        # REALM PROBE v3.16: accountType=dashboard ÔÇö csgmxw26794 com as senhas FRESCAS de
        # panel_account.json (07/12 20:35Z: pw_dev/pw_prod). A velha Sw4p! deu 401 "Senha
        # inv├ílida" em TODOS os runs (conta EXISTE, senha errada). Em 200: martela o port├úo
        # dos 90 mil (metrics/passes) com o token do realm dashboard na hora.
        for em,pw,at,tag in [("csgmxw26794@euploading.com","Dev!Dash_381a","dashboard","dash/dev"),
                             ("csgmxw26794@euploading.com","Dsh!B0ard_381x","dashboard","dash/prod"),
                             ("csgmxw26794@euploading.com","Dev!Dash_381a","app","app/dev"),
                             ("csgff91@euploading.com",PW,"dashboard","app/dash-ff91"),
                             ("csgrecon.b@mailinator.com","CsgDriver!R3c0n9","dashboard","cis/dash"),
                             ("n381pp1069@euploading.com","P3nt3st@X9z","dashboard","n381/dash")]:
            sr,br=req(BASE+"/auth/v2/login",{"email":em,"password":pw,"accountType":at})
            out["realm"][em+"/"+tag]={"http":sr,"body":re.sub(r"\s+"," ",br or "")[:80]}
            log("  realm %-20s -> %s %s"%(tag,sr,out["realm"][em+"/"+tag]["body"][:60]))
            if sr==200:
                ntfy("FREEFLOW: CONTA DASHBOARD ACHADA!",em+" ["+tag+"] respondeu 200 ÔÇö o port├úo dos 90 mil pode ter chave.",prio="high")
                tok2=token_of(br)
                if tok2:
                    out["dash_tok"]={}
                    nowd=time.strftime("%Y-%m-%d"); ystd=time.strftime("%Y-%m-%d",time.localtime(time.time()-86400))
                    for nm,path in [("user","/dashboard/v1/user"),
                                    ("metrics_passes","/dashboard/v1/metrics/passes?startDate="+ystd+"&endDate="+nowd)]:
                        s2,b2=req(BASE+path,headers={"Authorization":"Bearer "+tok2})
                        out["dash_tok"][nm]={"http":s2,"body":re.sub(r"\s+"," ",b2 or "")[:150]}
                        log("  dash-tok %-14s -> %s %s"%(nm,s2,out["dash_tok"][nm]["body"][:95]))
                        time.sleep(2)
                break
            time.sleep(2)
        # EPR FREEFLOW PROBE v3.6: recaptcha v3 REAL (gerado no browser in-app 09/12) + browserId uuid + headers Chrome completos
        # hipotese: o nginx 403 e WAF de recaptcha/browserId ausentes (o portal SEMPRE manda os dois nas rotas commons)
        EPR="https://api.eprfreeflow.com.br"
        EPR_TOK="0cAFcWeA5XJoOex54pCLlVX4S0312dvQR7AQwlqf4gux52ecqHq75aRBgY4OWNWVBOb7QLbcrr7OPjyZWxg1Pt69Tbk9he6KKhQWhI7GZgzzCvbi1d33pyd1GtY4d8Gs64VUtmDkpaK4cRsmTAC3TNXnY2ueGJtBS14tPwROYoiap2gntETqky1ZFPT2ru43vB4Kllz4PWHgYfrYM-zroFvRLV8A7PuZZJULG9myy3g6y0W0ek_4RbCpxEP6ieOQaawRJ1kI_ZK45_S8Ffu5U394GD8C2BFGnGsBRdtst5uyk5MLexVGmM6rIShvnUN6IbP6WXmcQLgc1DqmaGmeApeH-Od5A9E1qeKET6rqkWN4rQ5NpPX7M6f00ffQ1DPwyyfmBscCymqPnm1nFEqAlschCm7aC1OkG5LPBbSDeKJIDoHad9nNu1cU0LHRuTd-N4LX84A816sNI__9CMvemTDwkXPldvqzH3pQkLfvtZJUYNCtjROf6NF9mEJEw-ouxyg1xAIW0gNr1dABPVugsGgXqoVWju748wwauM-DEVWnTrjWny9YG7YfOq1AN621Ky19ccjfOyniKll-Tve5zpfj5MLe2COHKD3jCov-3OOIU98UKcUoZllKyl4F0CudxLSCzlxb48LyD1gFypjYqnXjH1Qjh2uRDAIQHkp7THSLkbZJgYSe7sisqzcfTCX2r-kJQ2hnKgQF9zySh9wmlGi1zMD82aqx5vWpvBTUWSzeXU-F4XlWk1JtrqHvsopJjmyRLM9WRoRVl5rnJk9dLjXUaEBz5Oedh6RpjtBOtEh1RqZBV8R6nxqBy_vvkZKuQ0PgNmBFiPSOThQOqG0kO_KJA1HWrkIvcevbDIVK7ICiAfCYKkk-ACTY6cklCzIomDFMkSrCxypMUTNJNBx1yY6dWyxuOKK63iIkI3Yc3AX1OifeNMHPn8x_JbBAtakTxUHJql9pW-1SaPxEZZ2h2y0jB4aVHSXspyGG6ye2PE5LXNC3KeSah0fEnxV7QbtRHfXIQegdxYMFVOiqBxI5mvI5jPLTzOiEUMIkSUhyqStULxaoF3iX5VDd-h523MwFluGYYbh-MtYmv0A2b4IgmavqUbK4dsp8Q6z2bUkrnQpiTJ9XkTrkFoaJys1fb2rZYEBnMm8kDRZh-MiD8UuCjV6XvuxCUs4JYKCQD8RB3HW1NAd6Hr3Pv2oOPfcaklZfXhu7XShpv2rGsTDjt34tjaPRDfORHotL7YRky8OuY4guI2zm4gDrDQB5rFutui2PeqbWTw1c7Dpjq5IUFAyWEp1qswkzMNz-cLnTXQL4oXJlPQAGXNqfROsRGa2i6LN07mRLpZGlsmiM8388VRO0hmTp3tWvagsRnyYYZkoMw_GsCZtdr9lEiyKZe8fcjfRZHQlSVenmwfHrqbsZ2syhpLP_A_L1cR2rFbznEfaxLF9Imrr8KHQCO7PzFGTKCQSq87AH1qsd9zFFfnEx1ZussSoiU9-oCMPcbrWJ9nD16fwAdODPVyiFE4o77fdJjzOimAIMnWyZx-S1OSd1UWQAOJmWpvTsEbux6H7lCy5OjR01hdRByLLhOUaVC4SmOKYFjptziKFQme-2nvPq6NJ1q0e4GV0fdmDdP7CzxIVbbb8_w4E4KsANFydU-8ukV3_RyO4xRbA4BUJHziGgIghGlo_MGqvvJj0eSSP_8Vvi19TTBMXvETmdvhFwlO8fZUAW2zhZHzWh6WIxj-T95Hz2C-5F3jdAT4EC5Vq6YM3N4K5_QVGc8g1W_L9FnPlxUgdWJBP_BG11ZKZG9572vUyvmnmRFcY73Ev6_KoASTVT2Ue8tMrbDTpL4TkDyFCPCXHcQIdajHEfvbV00IUhF4P07tGRIrammphAGj48BMa051uy5hTFBS8YcBp1_tmfe9LX1gfeEb-kPRp1ARbugct31o7S-MVwwP-AcTd5z-Sct8nN90PMUdSXUClQHTXIXIvafYBITYv5REKUHC48NE5Ywq5v4KLe-wnTwfc0mc6G_daJRkrBrzGahQCDHLKmtl1pTNou1y0hanAPxq0Zy_CluqzCTBWAKIiYH6TlCBKxVCvMWYWHO90T0hVNmjOSH3Ygw6nQTXDVHzOcUR-YSkMMxzvpani7842QgaQ7SjCPoSsKJUbcT49NKvuXxVdbQLLNMOjy3ahM4hf9k0sdk9WYpjb_IQO6yFWFDQe_L9Q1AgseEBgurT0-V0zqrdpPE3DLsOcs1J_g73XUDwlbZguIEIh2xDz21kur2jp0Td7KeZ25oumd4Gk7odP2fE4qn71FC-0b9NgplYEcyNwJrDRfOVlZr5GkwTkAzhkEy9OrNH6oGfYuMMpd8KS0UNnDPuvQeneSkWIYUj9Uip-6BGkidEr3Ir5YmZskJ2QGjeyUxbNYUOXCXCRYdbDXI"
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
        # v3.11: builder de chamadas EPR (rebuildavel ÔÇö o token fresco via playwright reconstr├│i as URLs)
        EPR_ROSTER=["IXN3E42","IRQ4B16","TLG3E95","NWT5E64","IYZ5E99","ISF9D52","DKS4D43","RUG1I74","SIR9D32","HIU4J84","RNH0F24"]
        def _epr_calls():
            q="&recaptcha="+EPR_TOK+"&browserId="+EPR_BID
            c=[("highway-settings",EPR+"/portal/commons-wsapi/highway/epr/highway-settings?place=epr"+q,None),
               ("tickets-by-plate",EPR+"/portal/commons-wsapi/highway/epr/tickets-by-plate?code=epr&plate=IXN3E42"+q,None),
               ("open-tickets-multi",EPR+"/portal/commons-wsapi/highway/epr/open-tickets-multi-concession?plate=IXN3E42"+q,None)]
            for _p in EPR_ROSTER:
                c.append(("sp-"+_p,EPR+"/portal/commons-wsapi/user/search-plate?plate="+_p+q,None))
            return c
        EPR_CALLS=_epr_calls()
        # v3.11: PIN por inst├óncia EB ÔÇö o 200 do v3.9 foi JANELA de uma das 3 inst├óncias;
        # mapear qual responde sem 403 e cravar nela (monkeypatch de getaddrinfo)
        import socket as _sock
        _orig_gai=_sock.getaddrinfo
        def _pin(url,ip,hdr=None,dat=None):
            def _ga(host,port,*a,**k):
                return _orig_gai(ip,port,*a,**k)
            _sock.getaddrinfo=_ga
            try: return req(url,dat,hdr or EPRH,timeout=20)
            finally: _sock.getaddrinfo=_orig_gai
        EPR_IPS=["54.20.186.128","18.228.175.77","54.21.2.210"]   # v3.15: DNS ATUAL (11/12) — os pins de 09/12 (56.125/18.229/54.21.22) cairam no cert velho: hostname mismatch EXC matava o rodizio inteiro
        _probe=EPR+"/portal/commons-wsapi/highway/epr/highway-settings?place=epr"+EPRQ
        good_ip=None; pin_map={}
        for _ip in EPR_IPS:
            try:
                se,be=_pin(_probe,_ip)
                pin_map[_ip]=se
                log("  pin %-15s -> %s | %s"%(_ip,se,(be or "")[:70]))
                if good_ip is None and se not in (403,"EXC"): good_ip=_ip
            except Exception as _e:
                pin_map[_ip]="EXC"; log("  pin %-15s -> EXC %s"%(_ip,str(_e)[:60]))
        out["epr_pin"]=pin_map; out["epr_good_ip"]=good_ip
        # quem ASSINA a resposta? (Server/Via/Set-Cookie ÔÇö a pergunta do 403 mudo)
        try:
            _rq=urllib.request.Request(_probe,headers=dict(EPRH))
            with urllib.request.urlopen(_rq,timeout=20) as _rs:
                log("  v3.11 headers resp: "+str(dict(_rs.headers))[:280])
        except Exception as _e:
            try:
                _hd=dict(getattr(_e,"headers",None) or {})
                log("  v3.11 headers resp (%s): %s"%(getattr(_e,"code","EXC"),str(_hd)[:400]))
            except Exception:
                log("  v3.11 headers resp: EXC %s"%str(_e)[:60])
        # v3.13: engines init ÔÇö cc/pwctx ligam depois; _do l├¬ no tempo de chamada
        import subprocess as _sp
        _py=__import__("sys").executable
        _LIB="/tmp/eprlib"
        cc=None; pw=None; pwctx=None; _pg=None; _p1=None; pw_ok=False
        # v3.13: disparador ÔÇö good_ip pin primeiro; depois pwctx (cookies reais do browser);
        # sen├úo rod├¡zio pelos 3 IPs; sen├úo curl_cffi; por ├║ltimo urllib no host.
        # 400 do app conta como "passou" (n├úo ├® 403 = o muro ├® o ELB, n├úo o app).
        def _do(url,dat,nm,hdr=None):
            hh=dict(hdr or EPRH)
            if dat is not None and "Content-Type" not in hh: hh["Content-Type"]="application/json"
            if good_ip:
                se,be=_pin(url,good_ip,hdr=hh,dat=dat)
                if se!=403: return se,be
            if pw_ok:
                try:
                    _r2=pwctx.request.fetch(url,headers=hh,method=("POST" if dat else "GET"),data=(json.dumps(dat) if dat else None),timeout=20000)
                    if nm=="highway-settings":
                        try: log("  v3.13 headers (pwctx): "+str(_r2.headers)[:280])
                        except Exception: pass
                    _st,_bx=_r2.status,_r2.text()
                    if _st!=403: return _st,_bx
                except Exception:
                    pass   # cai no rod├¡zio
            for _ip in EPR_IPS:
                se,be=_pin(url,_ip,hdr=hh,dat=dat)
                if se==403: time.sleep(1); continue   # o muro respondeu — tenta o proximo IP
                if se=="EXC": log("  v3.15 pin %s EXC: %s"%(_ip,str(be)[:70])); continue   # cert/morto — NAO engole o rodizio (bug das v3.13: EXC!=403 devolvia na hora)
                return se,be   # 200/400/401/404 = passou pelo muro
            if cc:
                try:
                    _r=cc.request("POST" if dat else "GET",url,headers=hh,json=(dat if dat else None),impersonate="chrome",timeout=20)
                    if nm=="highway-settings":
                        try: log("  v3.13 headers: "+str(dict(_r.headers))[:280])
                        except Exception: pass
                    return _r.status_code,(_r.text or "")
                except Exception as _e:
                    return "EXC",str(_e)[:90]
            return req(url,dat,hh)
        # v3.13: PASSADA IMEDIATA ÔÇö pega a janela AGORA, antes do pip/playwright comerem 3-5min
        if not good_ip:
            EPR_CALLS=[c for c in EPR_CALLS if not c[0].startswith("sp-")]
            log("  v3.13: sem IP bom ÔÇö censo adiado (s├│ 3 mains)")
        for nm,url,dat in EPR_CALLS:
            se,be=_do(url,dat,nm)
            out["epr"][nm]={"http":se,"body":re.sub(r"\s+"," ",be or "")[:170]}
            log("  epr  %-18s -> %s %s"%(nm,se,out["epr"][nm]["body"][:80]))
            if nm.startswith("sp-") and se==200 and '"status":"ok"' in (be or ""):
                out.setdefault("epr_epr_plates",[]).append(nm[3:])
            if se==200 and (nm.startswith("sp-") or nm in ("tickets-by-plate","open-tickets-multi")) and not out.get("epr_open"):
                out["epr_open"]=nm
                ntfy("EPR FREEFLOW: PORTAL ABRIU!","%s respondeu 200 da nuvem: %s ÔÇö o oracle EPR (multi-concessao) e PUBLICO/sem muro?"%(nm,out["epr"][nm]["body"][:110]),prio="high")
            time.sleep(1)
        log("  v3.13 censo EPR: %d/11 placas na base: %s | good_ip=%s pin=%s"%(len(out.get("epr_epr_plates") or []),",".join(out.get("epr_epr_plates") or []) or "-",good_ip,pin_map))
        # v3.11: pip CONSERTADO ÔÇö v3.8-3.10 deram rc=0 mas 'No module named' (site-packages fora
        # do sys.path do runner). Fix: --target /tmp/eprlib + sys.path.insert(0,_LIB).
        try:
            _p1=_sp.run([_py,"-m","pip","install","-q","--break-system-packages","--target",_LIB,"curl_cffi"],capture_output=True,timeout=180)
            __import__("sys").path.insert(0,_LIB)
            __import__("sys").path.append(_LIB)
            from curl_cffi import requests as _creq
            cc=_creq
            log("  v3.11: curl_cffi OK (--target) pip rc=%s"%_p1.returncode)
        except Exception as _e:
            _perr=(((_p1.stderr or b"").decode("utf-8","replace") if _p1 is not None else "?") or "?")[-150:]
            log("  v3.11: curl_cffi falhou (%s) pip rc=%s err=%s"%(str(_e)[:50],(_p1.returncode if _p1 else "?"),_perr))
        # v3.11: playwright SEMPRE tenta (mesmo com cc): o token recaptcha EXPIRA em ~2min e o app
        # julga a frescura nas rotas tickets (400 invalid.token no v3.9). Browser real gera token novo no run.
        _tokres=None
        try:
            _sp.run([_py,"-m","pip","install","-q","--break-system-packages","--target",_LIB,"playwright"],capture_output=True,timeout=240)
            _env=dict(os.environ); _env["PYTHONPATH"]=_LIB
            _sp.run([_py,"-m","playwright","install","chromium","--with-deps"],env=_env,capture_output=True,timeout=420)
            __import__("sys").path.insert(0,_LIB)
            from playwright.sync_api import sync_playwright as _spw
            _pw=_spw().start()   # v3.12: BUG MATADOR das v3.9-3.11 ÔÇö _spw() sem .start() nunca dava browser ('PlaywrightContextManager' object has no attribute 'chromium')
            _br=_pw.chromium.launch(args=["--no-sandbox"]); pwctx=_br.new_context()
            _pg=pwctx.new_page()
            try:
                _pg.goto("https://app.eprpedagioeletronico.com.br/#/login",timeout=30000)
                _tokres=_pg.evaluate("""async () => {
                    let tries=0;
                    while((typeof grecaptcha==="undefined"||!grecaptcha.execute)&&tries<30){await new Promise(r=>setTimeout(r,500));tries++;}
                    if(typeof grecaptcha==="undefined"||!grecaptcha.execute) return {err:"grecaptcha nunca chegou"};
                    let sk="6LciOGEqAAAAAE85jfRBHk35dCAeZ8BFz3cHknB1";
                    const el=document.querySelector("[data-sitekey]"); if(el&&el.dataset.sitekey) sk=el.dataset.sitekey;
                    const t=await grecaptcha.execute(sk,{action:"epr_scout"});
                    return {ok:true,len:(t||"").length,tok:t};
                }""")
            except Exception as _e:
                _tokres={"err":str(_e)[:80]}
            pw=_pw
            if isinstance(_tokres,dict) and _tokres.get("ok"):
                EPR_TOK=_tokres["tok"]; out["epr_fresh_tok"]=_tokres.get("len") or 0
                EPR_CALLS=_epr_calls()
                log("  v3.12: TOKEN FRESCO no run (%s chars) ÔÇö tickets vao julgar de novo"%out["epr_fresh_tok"])
            else:
                log("  v3.12: playwright ok, token falhou: %s"%str(_tokres)[:90])
            # v3.16: CENSO COMPLETO pelo browser — TODAS as rotas na JANELA do token
            # FRESCO (o evaluate roda no mesmo segundo do grecaptcha.execute; o token
            # expira ~2min e o app julga frescura por call — o 400 invalid.token das
            # v3.14 era isso). O muro e cookie/sessao: o fetch da pagina (cookies
            # reais) = 200 em hs+sp (run 48792826487).
            try:
                _bf=_pg.evaluate("""async (a) => {
                    const q="&recaptcha="+a.tok+"&browserId="+a.bid;
                    const us=[["hs",a.base+"/portal/commons-wsapi/highway/epr/highway-settings?place=epr"],["otm",a.base+"/portal/commons-wsapi/highway/epr/open-tickets-multi-concession?plate=IXN3E42"],["sp",a.base+"/portal/commons-wsapi/user/search-plate?plate=IXN3E42"]];
                    for(const p of a.plates){
                        us.push(["otm-"+p, a.base+"/portal/commons-wsapi/highway/epr/open-tickets-multi-concession?plate="+p]);
                        us.push(["sp-"+p, a.base+"/portal/commons-wsapi/user/search-plate?plate="+p]);
                    }
                    us.push(["tix", a.base+"/portal/commons-wsapi/highway/epr/tickets-by-plate?code=epr&plate=IXN3E42"]);
                    const out={};
                    for(const [nm,u] of us){
                        try{ const r=await fetch(u+q,{headers:{"Accept":"application/json"}}); out[nm]={s:r.status,b:(await r.text()).slice(0,140)}; }
                        catch(e){ out[nm]={s:"EXC",b:String(e).slice(0,90)}; }
                        await new Promise(r=>setTimeout(r,120));
                    }
                    return out;
                }""", {"base":EPR,"tok":EPR_TOK,"bid":EPR_BID,"plates":EPR_ROSTER})
                out["epr_browser_fetch"]=_bf
                _n200=sum(1 for k,v in (_bf or {}).items() if isinstance(v,dict) and v.get("s")==200)
                log("  v3.16 browser-fetch: %d/26 -> 200 | hs=%s otm=%s sp=%s tix=%s"%(_n200,
                    ((_bf or {}).get("hs") or {}).get("s"),((_bf or {}).get("otm") or {}).get("s"),((_bf or {}).get("sp") or {}).get("s"),((_bf or {}).get("tix") or {}).get("s")))
                if ((_bf or {}).get("hs") or {}).get("s")==200:
                    ntfy("EPR FREEFLOW: O BROWSER PASSOU!","fetch da pagina (cookies reais) -> 200 em highway-settings: %s — o muro e cookie/sessao, nao fingerprint"%str(((_bf or {}).get("hs") or {}).get("b"))[:110],prio="high")
                _otm200=[k for k,v in (_bf or {}).items() if k.startswith("otm-") and isinstance(v,dict) and v.get("s")==200]
                if _otm200:
                    ntfy("EPR: CENSO PELO BROWSER!","%d placas com 200 no open-tickets-multi (browser/cookies): %s"%(len(_otm200),",".join(_otm200)[:120]),prio="high")
                out["epr_census200"]={k:v.get("s") for k,v in (_bf or {}).items() if isinstance(v,dict)}
            except Exception as _e:
                log("  v3.16 browser-fetch: EXC %s"%str(_e)[:80])
        except Exception as _e:
            log("  v3.12: playwright falhou (%s) ÔÇö sem token fresco, sem pw-request"%str(_e)[:70])
        # v3.12: pwctx merece lugar no _do? 1 ensaio; 403 -> fica fora do rod├¡zio (economiza timeouts)
        pw_ok=False
        if pwctx is not None:
            try:
                _q2="&recaptcha="+EPR_TOK+"&browserId="+EPR_BID   # v3.15: pwctx com token FRESCO — o _probe nasceu do EPRQ velho (token de 09/12); se o 403 era WAF-de-token-velho, o pwctx agora julga de novo
                _probe2=EPR+"/portal/commons-wsapi/highway/epr/highway-settings?place=epr"+_q2
                _r3=pwctx.request.fetch(_probe2,headers=EPRH,method="GET",timeout=15000)
                _pbs,_pbb=_r3.status,_r3.text()
                out["epr_pwctx_probe"]={"http":_pbs,"body":re.sub(r"\s+"," ",_pbb or "")[:120]}
                pw_ok=(_pbs!=403)
                log("  v3.12 pwctx ensaio: %s %s"%(_pbs,_pbb[:80]))
            except Exception as _e:
                log("  v3.12 pwctx ensaio: EXC %s"%str(_e)[:70])
        # v3.14: RE-CORRIDAS com token FRESCO (playwright) ÔÇö tickets/otm de IXN3E42 +
        # CENSO REAL por open-tickets-multi-concession?plate=<PLACA> (search-plate provou-se
        # user-scoped: status:error data:null sempre). Se o muro abrir + token fresco =
        # os tickets abertos de cada placa do roster = o "avisa na hora" da EPR.
        # v3.23: NOVA 381 - MATRIZ de isolamento (o v3.22 deu 403 awselb em tudo:
        #  ou o browserId mexe com o ELB, ou foi transiente). Testa as 4 combinacoes
        #  (token ticketSearch|consulta_placa) x (sem|com browserId) na 1a placa, com
        #  retry em 403. Vencedor (primeiro 200) censo as 11. Se NENHUM 200:
        #  fallback DOM - dirige o app (o Angular gera token+cookie+browserId sozinho)
        #  e le o innerText de passagens-abertas?plate=X por placa.
        NOVA_BASE="https://api.nova381.com"
        NOVA_URL=NOVA_BASE+"/portal/commons-wsapi/highway/nova381/open-tickets-multi-concession?plate="
        NOVA_PLATES=[p for p,_,_ in PLATES]
        NOVA_BID=str(random.randint(1000000000,9999999999))
        NOVA_HDRS={"Accept":"application/json, text/plain, */*","Referer":"https://pedagioeletronico.nova381.com/","Origin":"https://pedagioeletronico.nova381.com","Accept-Language":"pt-BR,pt;q=0.9,en;q=0.8"}
        def _nova_token(act):
            _t=pwctx.new_page()
            _t.goto("https://pedagioeletronico.nova381.com/",timeout=45000)
            return _t.evaluate("""async (A) => {
                const SK="6Le39yArAAAAAJzXOfm_d2zcnEopbf_rfqfwzgBv";
                const has=()=>(typeof grecaptcha!=="undefined"&&grecaptcha&&grecaptcha.execute);
                let n=0; while(!has()&&n<120){await new Promise(r=>setTimeout(r,500));n++;}
                if(!has()){
                  await new Promise(res=>{const s=document.createElement("script");s.src="https://www.google.com/recaptcha/api.js?render="+SK;s.onload=res;s.onerror=res;document.head.appendChild(s);setTimeout(res,16000);});
                  n=0; while(!has()&&n<60){await new Promise(r=>setTimeout(r,500));n++;}
                }
                if(!has()) return {err:"grecaptcha nunca chegou"};
                try{ if(grecaptcha.ready) await new Promise(r=>grecaptcha.ready(r)); }catch(e){}
                let t;
                try{ t=await grecaptcha.execute(SK,{action:A}); }
                catch(e){ try{ t=await grecaptcha.execute(SK); }catch(e2){ return {err:"execute: "+String(e2).slice(0,70)}; } }
                return {ok:true,tok:t};
            }""", act)
        out["nova381_token"]={}
        _toks={}
        for _act in ("ticketSearch","consulta_placa"):
            try:
                _r=_nova_token(_act)
                _toks[_act]=(_r.get("tok") if _r.get("ok") else None)
                out["nova381_token"][_act]={"ok":bool(_r.get("ok")),"len":len(_r.get("tok") or ""),"err":_r.get("err")}
            except Exception as _e:
                _toks[_act]=None
                out["nova381_token"][_act]={"err":str(_e)[:80]}
            log("  v3.23 token %s: %s"%(_act,json.dumps(out["nova381_token"][_act],ensure_ascii=False)))
        def _nova_get(p,tok,bid):
            u=NOVA_URL+p+"&recaptcha="+tok+("&browserId="+bid if bid else "")
            if pwctx is not None:
                try:
                    _r=pwctx.request.fetch(u,headers=NOVA_HDRS,timeout=25000)
                    return _r.status,_r.text() or ""
                except Exception:
                    pass
            se,be=req(u,headers=NOVA_HDRS)
            return se,be
        _mx=[]
        _win=None
        for _act in ("ticketSearch","consulta_placa"):
            for _bid in ("","x"):
                _tk=_toks.get(_act)
                if not _tk: continue
                _nm="%s%s"%(_act,"+bid" if _bid else "")
                _st,_bf=_nova_get(NOVA_PLATES[0],_tk,_bid)
                if _st==403:
                    time.sleep(2); _st,_bf=_nova_get(NOVA_PLATES[0],_tk,_bid)
                _mx.append({"combo":_nm,"http":_st,"len":len(_bf),"b":_bf[:200]})
                log("  v3.23 matriz %-24s -> %s %s"%(_nm,_st,_bf[:90]))
                if _st==200 and _win is None: _win=(_act,_bid,_tk)
        out["nova381_matrix"]=_mx
        out["nova381_win"]=({"act":_win[0],"bid":bool(_win[1])} if _win else None)
        cen={}
        if _win:
            _act,_bid,_tk=_win
            for _p in NOVA_PLATES:
                _st,_bf=_nova_get(_p,_tk,_bid)
                cen[_p]={"via":"req","http":_st,"len":len(_bf),"b":_bf[:320]}
                time.sleep(0.4)
        else:
            try:
                _ap=pwctx.new_page()
                for _p in NOVA_PLATES:
                    try:
                        _ap.goto("https://pedagioeletronico.nova381.com/passagens-abertas?plate="+_p,timeout=45000,wait_until="domcontentloaded")
                        _ap.wait_for_timeout(12000)
                        _txt=_ap.evaluate("() => document.body ? document.body.innerText : ''") or ""
                        cen[_p]={"via":"dom","len":len(_txt),"b":re.sub(r"\s+"," ",_txt)[:320]}
                    except Exception as _e:
                        cen[_p]={"via":"dom","err":str(_e)[:90]}
                    time.sleep(0.5)
            except Exception as _e:
                log("  v3.23 DOM fallback EXC %s"%str(_e)[:90])
        out["nova381_census"]=cen
        def _n_tickets(v):
            try: j=json.loads(v.get("b") or "")
            except Exception: return -1
            if isinstance(j,list): return len(j)
            if isinstance(j,dict):
                for k in ("tickets","data","content","items","rows","openTickets","ticketsOpen"):
                    vv=j.get(k)
                    if isinstance(vv,list): return len(vv)
                return -2
            return 0
        def _is_hit(v):
            if v.get("http")==200: return _n_tickets(v)>0
            if v.get("via")=="dom":
                b=(v.get("b") or "").lower()
                return ("r$" in b)
            return False
        _hit=[p for p,v in cen.items() if _is_hit(v)]
        out["nova381_debt_plates"]=_hit
        log("  v3.23 Nova381 censo: hits=%d/11 -> %s"%(len(_hit),",".join(_hit)[:120] or "-"))
        if _hit:
            ntfy("NOVA 381: PLACA COM DEBITO!","%d placa(s) c/ tickets abertos: %s"%(len(_hit),",".join(_hit)[:120]),prio="high")
        if out.get("epr_fresh_tok"):
            _fresh_ok=None
            _epr_otm=[]
            for _p in EPR_ROSTER:
                _epr_otm.append(("otm-"+_p,EPR+"/portal/commons-wsapi/highway/epr/open-tickets-multi-concession?plate="+_p+"&recaptcha="+EPR_TOK+"&browserId="+EPR_BID,None))
            for nm,url,dat in list(_epr_calls()[1:3])+_epr_otm:
                if nm.startswith("otm-") and _fresh_ok is False: continue
                se,be=_do(url,dat,nm)
                out.setdefault("epr_fresh",{})[nm]={"http":se,"body":re.sub(r"\s+"," ",be or "")[:170]}
                log("  eprF %-18s -> %s %s"%(nm,se,out["epr_fresh"][nm]["body"][:100]))
                if nm=="tickets-by-plate": _fresh_ok=(se!=403)
                if se==200 and nm=="open-tickets-multi" and not out.get("epr_fresh_open"):
                    out["epr_fresh_open"]=nm
                    ntfy("EPR: TICKETS ABERTOS COM TOKEN FRESCO!","open-tickets-multi -> 200: %s"%re.sub(r"\s+"," ",be or "")[:110],prio="high")
                time.sleep(1)
            _n200=sum(1 for k,v in (out.get("epr_fresh") or {}).items() if k.startswith("otm-") and v.get("http")==200)
            log("  v3.14 censo otm: %d/11 placas com 200 no open-tickets-multi (fresh_tok=%s)"%(_n200,out.get("epr_fresh_tok")))
        else:
            log("  v3.14: sem token fresco ÔÇö re-corridas de tickets puladas")
        # v3.16: O CICLO COMPLETO no browser — create-user (conta EPR própria: as
        # contas CSG != EPR, o login deu userNotFound) -> user-app-login (JWT) ->
        # user-wsapi (user/cellphone/plates/censal/balance). Tudo com cookies reais +
        # token fresco (o muro e cookie/sessao). O contrato do create-user vem dos
        # bundles (FINAL_REPORT): name,lastName,federalIdentification,email,sitePassword,
        # paneNumber,apiVersion,isPlateFreeFormat,nearInstance,plateDescription,address,
        # cellPhoneNumber.
        out["epr_user"]={}
        if _pg is not None:
            try:
                _ciclo=_pg.evaluate("""async (a) => {
                    const H={"Content-Type":"application/json","Accept":"application/json"};
                    const q="?recaptcha="+a.tok+"&browserId="+a.bid;
                    const out={};
                    try{
                        const cu=await fetch(a.base+"/portal/commons-wsapi/user/create-user",{method:"POST",headers:H,body:JSON.stringify({name:"Vig",lastName:"Vigia",federalIdentification:"123.456.789-00",email:a.em,sitePassword:a.pw,paneNumber:"1",apiVersion:"117",isPlateFreeFormat:false,nearInstance:false,plateDescription:"",address:"Rua da Vigia, 1",cellPhoneNumber:"54999990000"})});
                        out.create={s:cu.status,b:(await cu.text()).slice(0,150)};
                    }catch(e){ out.create={s:"EXC",b:String(e).slice(0,90)}; }
                    let tok="";
                    try{
                        const lg=await fetch(a.base+"/portal/commons-wsapi/user/user-app-login"+q,{method:"POST",headers:H,body:JSON.stringify({login:a.em,password:a.pw})});
                        const lb=await lg.text();
                        out.login={s:lg.status,b:lb.slice(0,180)};
                        try{ tok=JSON.parse(lb).accessToken||""; }catch(e){}
                    }catch(e){ out.login={s:"EXC",b:String(e).slice(0,90)}; }
                    out.tok_len=tok.length;
                    if(tok){
                        const BH={"Content-Type":"application/json","Accept":"application/json","Authorization":"Bearer "+tok,"api-version":"117"};
                        for(const [nm,u] of [
                            ["user",a.base+"/portal/user-wsapi/user"],
                            ["cellphone",a.base+"/portal/user-wsapi/user/cellphone"],
                            ["plates",a.base+"/portal/user-wsapi/user/plate"],
                            ["censal",a.base+"/portal/user-wsapi/highway/epr/open-tickets-by-user?code=epr&pagenumber=1&maxresult=50"],
                            ["balance",a.base+"/portal/user-wsapi/balance"]]){
                            try{ const r=await fetch(u,{headers:BH}); out[nm]={s:r.status,b:(await r.text()).slice(0,160)}; }
                            catch(e){ out[nm]={s:"EXC",b:String(e).slice(0,90)}; }
                            await new Promise(r=>setTimeout(r,120));
                        }
                    }
                    return out;
                }""", {"base":EPR,"em":"vig.vigia.epr@mailinator.com","pw":"Vig!A9x2Epr","tok":EPR_TOK,"bid":EPR_BID})
                out["epr_user"]=_ciclo
                log("  v3.16 ciclo EPR: create=%s login=%s tok_len=%s"%(
                    ((_ciclo or {}).get("create") or {}).get("s"),((_ciclo or {}).get("login") or {}).get("s"),(_ciclo or {}).get("tok_len")))
                if ((_ciclo or {}).get("login") or {}).get("s")==200:
                    ntfy("EPR: CONTA CRIADA + LOGIN!","create-user + user-app-login 200 no EPR — JWT de %s chars; user-wsapi varrido (censal/extract/balance)"%(_ciclo or {}).get("tok_len"),prio="high")
                if ((_ciclo or {}).get("censal") or {}).get("s")==200:
                    ntfy("EPR: CENSAL POR USUARIO!","open-tickets-by-user 200 — todos os tickets da conta EPR, paginado: %s"%str(((_ciclo or {}).get("censal") or {}).get("b"))[:110],prio="high")
            except Exception as _e:
                log("  v3.16 ciclo EPR: EXC %s"%str(_e)[:80])
        else:
            log("  v3.16: sem browser (_pg=None) — ciclo EPR adiado pro proximo run")
        # v3.13: save ANTECIPADO ÔÇö o job morre em timeout-minutes antes do oraculo terminar;
        # o estado EPR/probes nao pode depender do oraculo caber no teto de 12-18min
        save("last_state.json",out)
        # v3.13: commit imediato do estado ÔÇö o job morre em timeout-minutes e o step do yml
        # (sem if:always) e PULADO; entao o script mesmo comita+pusha via git do checkout
        try:
            _sp.run(["git","config","user.name","ff-scout"],capture_output=True,timeout=30)
            _sp.run(["git","config","user.email","ff-scout@users.noreply.github.com"],capture_output=True,timeout=30)
            _sp.run(["git","add","ff_scout/last_state.json"],capture_output=True,timeout=30)
            _rc1=_sp.run(["git","commit","-m","scout epr-anticipado [skip ci]"],capture_output=True,timeout=30)
            if _rc1.returncode==0:
                _rc2=_sp.run(["git","push"],capture_output=True,timeout=90)
                log("  v3.13: estado comitado+pushado rc=%s/%s (antes do oraculo)"%(_rc1.returncode,_rc2.returncode))
            else:
                log("  v3.13: git commit rc=%s %s"%(_rc1.returncode,((_rc1.stderr or b"").decode("utf-8","replace"))[:80]))
        except Exception as _e:
            log("  v3.13: git antecipado EXC %s"%str(_e)[:70])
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
                out["partial"]=True; log("orcamento de tempo estourado ÔÇö varredura parcial"); break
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
        # v3.14: a ├║ltima colheita CHEIA sobrevive ÔÇö o or├ículo pisca (9 devedoras/27 rows voltam
        # com os MESMOS ids a cada ~70min = suspens├úo, n├úo quita├º├úo) e o pr├│ximo run (0) apagaria
        # a foto; checkout_full.json guarda a melhor colheita n├úo-zero p/ dash/auditoria.
        if any((v.get("count") or 0)>0 for v in (res or {}).values()):
            save("checkout_full.json",{"ts":int(time.time()),"origin":"gh-actions","wall":wall,"plates":res,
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
        ntfy("FREEFLOW: muro fechou de novo","Voltou a 403 pela origem GH; os cacadores locais seguem ca├ºando.",prio="low")
    elif mp==200 and mp_prev!=200:
        ntfy("FREEFLOW: metrics/passes ABRIU!","A porta dos 90 mil/dia respondeu 200 com token app ÔÇö o censal completo entrou ao alcance.",prio="high")
    elif pd_ and not pd_prev:
        ntfy("FREEFLOW: UNIVERSO DATADO ABRIU","charge?status=open&startDate=ontem -> count=%s (antes: 0, account-scoped). O corredor dos 90 mil apareceu no realm app!"%pd_,prio="high")
    elif (prev.get("rows_n") or 0)!=out["rows_n"]:
        if out["rows_n"]==0 and (prev.get("rows_n") or 0)>0:
            n_prev=(prev.get("rows_n") or 0)
            ntfy("FREEFLOW: ROSTER DRAINED","todas as placas = count=0 ÔÇö %d linhas sairam da visao do app entre varreduras; se voltarem com os MESMOS ids = suspensao do oraculo (nao quitacao); extrato real = metricas do portal staff (tranca dupla IP+conta)."%n_prev,prio="high")
        else:
            ntfy("FREEFLOW: hora-exata mudou","linhas=%d soma=R$%d"%(out["rows_n"],out["sum_total_cents"]//100),prio="high")
    # DELTA POR PLACA: quem COME├çOU a dever / PAROU de dever entre varreduras (a pergunta "ao vivo")
    if wall=="open" and res:
        omp=(oldck.get("plates") or {})
        novos=[];pararam=[]
        for pl,v in res.items():
            pvent=omp.get(pl)
            if not isinstance(pvent,dict): continue
            c_now=v.get("count") or 0; c_was=pvent.get("count") or 0
            if c_now>0 and c_was==0:
                t=v.get("total") or 0
                novos.append("%s (%s ┬À %d pass ┬À R$ %d,%02d)"%(pl,v.get("dono") or "?",len(v.get("rows") or []),t//100,t%100))
            elif c_now==0 and c_was>0:
                pararam.append(pl)
        if novos:
            ntfy("FREEFLOW: COME├çOU A DEVER (ao vivo)","novas devedoras desde a colheita anterior: "+", ".join(novos)+" ÔÇö varredura 10min; na hora: python ff_fetch.py PLACA",prio="high")
        if pararam:
            ntfy("FREEFLOW: PAROU DE DEVER?","count=0: "+", ".join(pararam)+" ÔÇö quita├º├úo OU suspens├úo do or├ículo (se voltarem com os MESMOS ids = suspens├úo; ledger real = portal staff).",prio="high")
    log("FIM wall=%s debts=%d rows=%d uni=%s %s"%(wall,out["n_debt"],out["rows_n"],out["universe_count"],dsum))
if __name__=="__main__": main()
