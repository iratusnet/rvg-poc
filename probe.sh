#!/usr/bin/env bash
# Probe v4 - o contrato real: api-version 117
set -u
API="https://api.rotaverdegoias.com.br"
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
hit(){
  local label="$1"; shift
  local out
  out=$(curl -s -o /tmp/x.txt -w '%{http_code} %{size_download} %{time_total}s' --max-time 12 -A "$UA" "$@" 2>/dev/null)
  echo "== $label => $out"
  head -c 200 /tmp/x.txt | tr '\n' ' '; echo; echo "---"
}
B1="/portal/commons-wsapi/user/search-states"
B2="/portal/commons-wsapi/highway/"
B3="/portal/user-wsapi/highway/"
B4="/portal/user-wsapi/user/plate"
B5="/portal/commons-wsapi/user/search-plate?plate=ABC1D23"
hit "v117 states"        "$API$B1" -H "api-version: 117"
hit "v117 highway-c"     "$API$B2" -H "api-version: 117"
hit "v117 highway-u"     "$API$B3" -H "api-version: 117"
hit "v117 plate"         "$API$B4" -H "api-version: 117"
hit "v117 search-plate"  "$API$B5" -H "api-version: 117"
hit "v117+X-Api-Version" "$API$B1" -H "X-Api-Version: 117"
hit "v117+Origin+Ref"    "$API$B3" -H "api-version: 117" -H "Origin: https://pedagioeletronico.rotaverdegoias.com.br" -H "Referer: https://pedagioeletronico.rotaverdegoias.com.br/"
hit "v117+Instance"      "$API$B3" -H "api-version: 117" -H "X-Instance: rotaverde"
hit "v999 states (probe)" "$API$B1" -H "api-version: 999"
echo "### PREFLIGHT com api-version"
curl -s -i -X OPTIONS --max-time 12 -A "$UA" -H "api-version: 117" -H "Origin: https://pedagioeletronico.rotaverdegoias.com.br" -H "Access-Control-Request-Method: GET" -H "Access-Control-Request-Headers: api-version" "$API$B3" 2>/dev/null | head -16
echo "### POST login vazio (ver se 403 cai pra 4xx-app)"
curl -s -o /tmp/x.txt -w 'post-login => %{http_code} %{size_download}\n' --max-time 12 -A "$UA" -X POST -H "api-version: 117" -H "Content-Type: application/json" -d '{}' "$API/portal/commons-wsapi/user/user-app-login"
head -c 200 /tmp/x.txt; echo