#!/usr/bin/env bash
# probe3 - anatomia do jschallenge hcdn: headers+corpo+JS / UA lottery / jar retry / time-based
set -u
BASE="https://rotaverdegoias.com.br"
FORMS="$BASE/wp-content/uploads/elementor/forms/"
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
OUT=/tmp/rvgp3; mkdir -p "$OUT"
log(){ echo "[$(date -u +%H:%M:%S)] $*" | tee -a "$OUT/probe3.log"; }
log "=== PROBE3 START ==="
curl -s -D "$OUT/h1.txt" -o "$OUT/b1.html" --max-time 25 -A "$UA" "$BASE/"
log "h1: $(head -1 "$OUT/h1.txt" | tr -d '\r') bytes=$(wc -c < "$OUT/b1.html")"
tr -d '\r' < "$OUT/h1.txt" | head -20
log "--- JS/cookie/meta do desafio ---"
grep -oE '<script[^>]*>' "$OUT/b1.html" | head -5
grep -oE 'setTimeout\([^;]{0,140}|document\.cookie[^;]{0,140}|location\.(reload|href)[^;]{0,90}|meta[^>]{0,120}' "$OUT/b1.html" | head -10
log "--- UA lottery (home) ---"
for ua in "curl/8.5.0" "Googlebot/2.1" "Wget/1.21" "Mozilla/5.0 (compatible; Discordbot/2.0)"; do
  c=$(curl -s -o /dev/null -w '%{http_code}' --max-time 20 -A "$ua" "$BASE/")
  log "UA[$ua] home=$c"
done
log "--- retry sem cookie / com jar / reuso ---"
curl -s -o "$OUT/b2.html" -w 'b2(2o-sem-cookie)=%{http_code} %{size_download}B\n' --max-time 25 -A "$UA" "$BASE/"
curl -s -c "$OUT/cj.txt" -o "$OUT/b3.html" -w 'b3(jar-salva)=%{http_code} %{size_download}B\n' --max-time 25 -A "$UA" "$BASE/"
curl -s -b "$OUT/cj.txt" -o "$OUT/b4.html" -w 'b4(jar-reuso)=%{http_code} %{size_download}B\n' --max-time 25 -A "$UA" "$BASE/"
head -8 "$OUT/cj.txt" 2>/dev/null
curl -s -b "$OUT/cj.txt" -o /dev/null -w 'forms-index(jar)=%{http_code}\n' --head --max-time 25 -A "$UA" "${FORMS}index.php/"
log "--- time-based: espera 32s e tenta de novo ---"
sleep 32
curl -s -o /dev/null -w 'apos-32s=%{http_code}\n' --max-time 25 -A "$UA" "$BASE/"
curl -s -o /dev/null -w 'forms-index(apos-32s)=%{http_code}\n' --head --max-time 25 -A "$UA" "${FORMS}index.php/"
log "=== PROBE3 END ==="