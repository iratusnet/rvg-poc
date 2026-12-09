#!/usr/bin/env python3
# ff_fetch.py — A API QUE AVISA NA HORA, NA SUA MAO.
#   python ff_fetch.py [PLACA...]        (default: IXN3E42)
#
# Fluxo: POST /auth/v2/login -> GET /app/v1/charge/open-summary?licensePlate=X
#        -> POST /app/v1/order/checkout-by-plate (a HORA EXATA de cada passagem)
# Key:   csgff91@euploading.com / CsgFf91!K7qZ   (conta app PROD — realm app)
# Rate:  30 req / 5 min por conta (pacing 11s abaixo)
# Gotchas: total em CENTAVOS · placa liquidada retorna tudo zero · 409 TOTAL_CHANGED
#          -> retry com currentTotal (implementado)
import json,re,time,sys,base64,urllib.request,urllib.error
BASE="https://api.freeflow.csg.com.br"
EMAIL="csgff91@euploading.com"; PW="CsgFf91!K7qZ"
def req(url,data=None,hdr=None,timeout=25):
    h={"User-Agent":"ff-fetch/1.0","Accept":"application/json"};h.update(hdr or {})
    if data is not None: h["Content-Type"]="application/json"
    r=urllib.request.Request(url,data=json.dumps(data).encode() if data is not None else None,headers=h)
    try:
        with urllib.request.urlopen(r,timeout=timeout) as resp: return resp.status,resp.read().decode("utf-8","replace")
    except urllib.error.HTTPError as e:
        try: return e.code,e.read().decode("utf-8","replace")
        except Exception: return e.code,""
    except Exception as e: return "EXC",repr(e)[:90]
def brl(c):
    try: c=int(c or 0)
    except Exception: c=0
    return "R$ %d,%02d"%(c//100,c%100)
ROSTER=["IXN3E42","IRQ4B16","TLG3E95","NWT5E64","IYZ5E99","ISF9D52","DKS4D43","RUG1I74","SIR9D32","HIU4J84","RNH0F24"]
_args=[a for a in sys.argv[1:] if a.strip()]
plates=ROSTER if (_args and _args[0]=="--roster") else [p.upper().strip() for p in _args] or ["IXN3E42"]
tok="";rtok="";exp=0
for i in range(1,9):
    s,b=req(BASE+"/auth/v2/login",{"email":EMAIL,"password":PW})
    m=re.search(r'"accessToken"\s*:\s*"([^"]+)"',b or "")
    if m:
        tok=m.group(1)
        try:
            j=json.loads(b); rtok=j.get("refreshToken") or ""
            pj=json.loads(base64.urlsafe_b64decode(tok.split(".")[1]+"=="))
            exp=pj.get("exp") or 0
        except Exception: pass
        break
    print("  muro: tentativa %d -> %s (retry em 12s — flapa curta)"%(i,s))
    time.sleep(12)
if not tok:
    sys.exit("  MURO fechado em 8 tentativas — rode de novo em instantes (ou leia ff_scout/last_state.json da nuvem)")
print("== A KEY ==")
print("  email:    %s"%EMAIL)
print("  senha:    %s"%PW)
print("  base:     %s"%BASE)
print("  bearer:   %s...%s  (%d chars)"%(tok[:26],tok[-10:],len(tok)))
print("  expira:   %s"%time.strftime("%d/%m/%Y %H:%M UTC",time.gmtime(exp)) if exp else "  expira:   ?")
print("  refresh:  %s...  (%d chars)"%(rtok[:20],len(rtok)))
H={"Authorization":"Bearer "+tok}
for pl in plates:
    s,b=req(BASE+"/app/v1/charge/open-summary?licensePlate="+pl,hdr=H)
    if s==429:
        time.sleep(26); s,b=req(BASE+"/app/v1/charge/open-summary?licensePlate="+pl,hdr=H)
    try: j=json.loads(b) if s==200 else {}
    except Exception: j={}
    print("\n== %s :: GET /app/v1/charge/open-summary -> HTTP %s"%(pl,s))
    print("   count=%s  total=%s  (rateAmount=%s discount=%s fee=%s maxChargesPerOrder=%s)"%(
        j.get("count"),brl(j.get("total")),brl(j.get("rateAmount")),brl(j.get("discount")),brl(j.get("fee")),j.get("maxChargesPerOrder")))
    tot=j.get("total") or 0
    if (j.get("count") or 0)>0 and tot>=1:
        body={"licensePlate":pl,"expectedTotal":tot,"paymentMethodCode":"pix"}
        s2,b2=req(BASE+"/app/v1/order/checkout-by-plate",body,H)
        if s2==429:
            time.sleep(26); s2,b2=req(BASE+"/app/v1/order/checkout-by-plate",body,H)
        if s2==409:
            cur=(json.loads(b2) or {}).get("currentTotal")
            print("   409 TOTAL_CHANGED -> currentTotal=%s (retry)"%cur)
            if cur:
                body["expectedTotal"]=cur
                s2,b2=req(BASE+"/app/v1/order/checkout-by-plate",body,H)
        try: od=json.loads(b2) if s2 in (200,201) else {}
        except Exception: od={}
        print("   POST /app/v1/order/checkout-by-plate -> HTTP %s (order id=%s status=%s)"%(s2,od.get("id"),od.get("status")))
        arr=od.get("chargesArr") or od.get("charges") or []
        for c in arr:
            print("    ⏱ %s | venc %s%s | %s | multa+juros %s | praça %s | faixa %s | tag %s"%(
                c.get("datetimeOccurrence"), c.get("dueDate"), " *VENCIDA*" if c.get("isOverdue") else "",
                brl(c.get("rateAmount")), brl((c.get("fine") or 0)+(c.get("interest") or 0)),
                c.get("plazaDescription") or "?", c.get("laneCode") or "?", c.get("tagIdentifier") or "-"))
        print("   (%d passagem(ns) no payload)"%len(arr))
    else:
        print("   -> sem cobrança aberta (spec: placa liquidada retorna tudo zero — histórico some do oráculo)")
    time.sleep(11)