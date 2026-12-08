#!/usr/bin/env bash
# Probe da API EB (api.rotaverdegoias.com.br) + app. - rodada no GitHub Actions
set -u
API="https://api.rotaverdegoias.com.br"
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
probe(){
  local u="$1"; shift
  local out
  out=$(curl -s -o /tmp/pb.txt -w '%{http_code} %{size_download} %{time_total}s' --max-time 15 -A "$UA" "$@" "$u" 2>/dev/null)
  echo "== $u => $out"
  head -c 200 /tmp/pb.txt | tr '\n' ' ' ; echo; echo "---"
}
echo "### GUESS DE PATHS NA API (EB)"
for p in "/" "/health" "/actuator/health" "/openapi.json" "/v3/api-docs" "/swagger-ui.html" "/docs" "/api" "/api/docs" "/passagens" "/veiculos" "/status" "/ws" "/socket.io/?EIO=4&transport=polling"; do
  probe "$API$p"
done
echo "### COM ORIGIN DO PORTAL (CORS real)"
probe "$API/" -H "Origin: https://pedagioeletronico.rotaverdegoias.com.br"
probe "$API/passagens" -H "Origin: https://pedagioeletronico.rotaverdegoias.com.br"
echo "### APP HOST"
probe "https://app.rotaverdegoias.com.br/"
echo "### DNS/whois rapido"
getent hosts api.rotaverdegoias.com.br || true