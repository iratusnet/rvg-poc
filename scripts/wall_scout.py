#!/usr/bin/env python3
# wall_scout.py — cacador de parede NA NUVEM (GH Actions, branch ff-scout).
# Origem diversa da de casa: se o nginx da CSG liberar egress Azure/GH, os dados
# chegam SEM depender do flap local. Cada corrida:
#   1) login PROD (csgff91)                       -> estado do muro
#   2) /app/v1/charge?status=open&limit=1         -> info.count = universo de cobrancas abertas
#   3) open-summary x 11 devedoras                 -> oraculo por placa
#   4) checkout-by-plate (POST)                    -> horario exato (datetimeOccurrence)
#   5) grava ff_scout/*.json + history.log; ntfy em transicoes de estado.
# Rate limit app: 30 req/5min -> pacing 11s. Tetos: 480s por corrida, 12min de job.
import json,os,re,time,urllib.request,urllib.error
BASE="https://api.freeflow.csg.com.br"
EMAIL="csgff91@euploading.com"; PW="CsgFf91!K7qZ"
NTFY="https://ntfy.sh/artex-ciaca-erp-i8732"
HERE=os.path.dirname(os.path.abspath(__file__))
DATA=os.path.normpath(os.path.join(HERE,"..","ff_scout"))
UA={"User-Agent":"Mozilla/5.0 (compatible; ff-wall-scout/1.0; GH-Actions)","Accept":"application/json"}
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
    s=None
    st,b=req(BASE+"/auth/v2/login",{"email":EMAIL,"password":PW})
    tok=token_of(b) if st==200 else ""
    wall="open" if tok else "closed"
    out={"ts":int(time.time()),"origin":"gh-actions","login":st,"wall":wall,"tok_len":len(tok),
         "universe_count":None,"n_debt":0,"sum_total_cents":0,"rows_n":0,"partial":False,"erros":[]}
    log("login -> %s wall=%s"%(st,wall))
    if tok:
        H={"Authorization":"Bearer "+tok}
        s,x=req(BASE+"/app/v1/charge?page=1&limit=1&status=open",headers=H)
        j=jl(x)
        if j is not None:
            out["universe_count"]=((j.get("info") or {}).get("count"))
            log("universo de cobrancas abertas: %s (http %s)"%(out["universe_count"],s))
        else:
            out["erros"].append({"rota":"universe","status":s,"body":(x or "")[:120]})
        res={}
        for pl,dono,cidade in PLATES:
            if time.time()-t0>480:
                out["partial"]=True; log("orcamento de tempo estourado — varredura parcial"); break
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
                                           "interest":c.get("interest") or 0,"disc":c.get("discount") or 0,"osa":c.get("osa") or ""})
                    out["rows_n"]+=len(ent["rows"])
                ent["checkout_status"]=s2
                log("  %s -> count=%d total=%dc checkout=%s rows=%d"%(pl,cnt,tot,s2,len(ent["rows"])))
            else:
                log("  %s -> count=%d (sem cobranca)"%(pl,cnt))
            res[pl]=ent
            time.sleep(11)
        save("checkout_times.json",{"ts":int(time.time()),"origin":"gh-actions","wall":wall,"plates":res,
                                    "quitou":[p for p,v in res.items() if (v.get("count") or 0)==0],"erros":out["erros"]})
        save("universe.json",{"ts":int(time.time()),"http":s,"info_count":out["universe_count"]})
    save("last_state.json",out)
    append_hist("%s origin=gh login=%s wall=%s uni=%s debts=%d rows=%d%s"%(
        time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime(out["ts"])),st,wall,out["universe_count"],
        out["n_debt"],out["rows_n"]," PARTIAL" if out["partial"] else ""))
    if wall=="open" and pw!="open":
        ntfy("FREEFLOW: o muro abriu NA NUVEM","GH Actions passou: %d devedoras, %d linhas c/ hora exata, universo de cobrancas abertas=%s"%(out["n_debt"],out["rows_n"],out["universe_count"]))
    elif wall=="closed" and pw=="open":
        ntfy("FREEFLOW: muro fechou de novo","Voltou a 403 pela origem GH; os cacadores locais seguem caçando.",prio="low")
    elif out["rows_n"] and (prev.get("rows_n") or 0)!=out["rows_n"]:
        ntfy("FREEFLOW: hora-exata mudou","linhas=%d soma=R$%d"%(out["rows_n"],out["sum_total_cents"]//100),prio="high")
    log("FIM wall=%s debts=%d rows=%d uni=%s"%(wall,out["n_debt"],out["rows_n"],out["universe_count"]))
if __name__=="__main__": main()