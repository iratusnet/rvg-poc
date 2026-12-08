#!/usr/bin/env bash
# Probe v2 - arvore /portal/*wsapi da API EB
set -u
API="https://api.rotaverdegoias.com.br"
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
probe(){
  local u="$1"; shift
  local out
  out=$(curl -s -o /tmp/pb.txt -w '%{http_code} %{size_download} %{time_total}s' --max-time 15 -A "$UA" "$@" "$u" 2>/dev/null)
  echo "== $u => $out"
  head -c 260 /tmp/pb.txt | tr '\n' ' ' ; echo; echo "---"
}
echo "### HEADERS DE UMA CHAMADA (quem serve o 403?)"
curl -s -D - -o /dev/null --max-time 15 -A "$UA" "$API/" | head -20
echo "### ARVORE /portal EXTRAIDA DO DART"
for p in \
  "/portal/commons-wsapi/highway/" \
  "/portal/user-wsapi/highway/" \
  "/portal/commons-wsapi/user/search-plate?plate=ABC1D23" \
  "/portal/user-wsapi/account/periods" \
  "/portal/pay-wsapi/payment/" \
  "/portal/user-wsapi/place/public/virtual-card/" \
  "/portal/commons-wsapi/user/search-states" \
  ; do probe "$API$p"; done
echo "### MESMA ARVORE COM ORIGIN DO PORTAL ANGULAR"
probe "$API/portal/user-wsapi/highway/" -H "Origin: https://pedagioeletronico.rotaverdegoias.com.br"
echo "### COM ACCEPT JSON"
probe "$API/portal/commons-wsapi/highway/" -H "Accept: application/json"
echo "### PATHS ALTERNATIVOS (sem /portal)"
for p in "/commons-wsapi/highway/" "/user-wsapi/highway/" "/highway/" "/api/portal/user-wsapi/highway/"; do probe "$API$p"; done