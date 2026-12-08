#!/usr/bin/env bash
# Probe v3 - matriz de headers/tenant + EB domain pelado + OPTIONS
set -u
API="https://api.rotaverdegoias.com.br"
EB="https://rotaverde.sa-east-1.elasticbeanstalk.com"
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
hit(){
  local label="$1"; shift
  local out
  out=$(curl -s -o /tmp/x.txt -w '%{http_code} %{size_download} %{time_total}s' --max-time 12 -A "$UA" "$@" 2>/dev/null)
  echo "== $label => $out"
  head -c 170 /tmp/x.txt | tr '\n' ' '; echo; echo "---"
}
BASES=(
  "/portal/commons-wsapi/highway/"
  "/portal/user-wsapi/highway/"
  "/portal/user-wsapi/user/plate"
  "/portal/commons-wsapi/list-active-highway-alerts"
  "/list-active-highway-alerts"
)
for b in "${BASES[@]}"; do
  hit "plain $b" "$API$b"
  hit "X-Instance $b" "$API$b" -H "X-Instance: rotaverde"
  hit "instance-lc $b" "$API$b" -H "instance: rotaverde"
  hit "query $b" "$API$b?instance=rotaverde"
done
echo "### EB DOMAIN NU (sem custom host)"
hit "eb-https highway" "$EB/portal/user-wsapi/highway/"
hit "eb-http highway" "http://rotaverde.sa-east-1.elasticbeanstalk.com/portal/user-wsapi/highway/"
echo "### OPTIONS PREFLIGHT"
curl -s -i -X OPTIONS --max-time 12 -A "$UA" -H "Origin: https://pedagioeletronico.rotaverdegoias.com.br" -H "Access-Control-Request-Method: GET" "$API/portal/user-wsapi/highway/" 2>/dev/null | head -14
echo "### COMBO browser-like (Origin+Referer+Accept)"
hit "combo $API/portal/user-wsapi/highway/" "$API/portal/user-wsapi/highway/" -H "Origin: https://pedagioeletronico.rotaverdegoias.com.br" -H "Referer: https://pedagioeletronico.rotaverdegoias.com.br/" -H "Accept: application/json"