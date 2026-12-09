#!/usr/bin/env bash
# RVG pdfmine — minerar a biblioteca de documentos da concessão Rota Verde Goiás
# Pergunta: "existe um sistema que passa todos os carros ao vivo / em tempo real nos pedágios?"
# Alvo: Anexo Q (Minuta de Contrato – Verificador OIA), TR Produto E1, esclarecimentos, Anexos.zip
set -u
export LC_ALL=C.UTF-8

UA="Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36 rvg-poc-pdfmine/1.0"
OUT=/tmp/pdfmine
LOG="$OUT/summary.txt"
MAXPDF=25
mkdir -p "$OUT"
: > "$LOG"

log() { printf '%s\n' "$@" | tee -a "$LOG"; }

RE='verificador|OIA|tempo real|tráfego|trafego|sensores|câmera|camera|placa|OCR|free.?flow|telemetria|pórtico|portico|controle de tráfego|fluxo livre|leitura de placa|cancela|barreira|sem parada|smarttag|etiqueta'

# --- dependências -----------------------------------------------------------
if ! command -v pdftotext >/dev/null 2>&1; then
  log "## instalando poppler-utils/unzip (apt)"
  sudo apt-get update -y >/dev/null 2>&1 || true
  sudo apt-get install -y poppler-utils unzip >/dev/null 2>&1 || true
fi

# --- mineração de um PDF local ----------------------------------------------
mine_pdf() { # $1=arquivo  $2=rótulo
  local f="$1" label="$2"
  local txt="${f%.pdf}.txt"
  if ! pdftotext -layout "$f" "$txt" 2>>"$LOG"; then
    log "   [$label] pdftotext FALHOU"
    return
  fi
  local pages nhits
  pages=$(pdfinfo "$f" 2>/dev/null | awk '/^Pages/{print $2}')
  nhits=$(grep -icE "$RE" "$txt" 2>/dev/null || echo 0)
  log "   [$label] paginas=${pages:-?} linhas=$(wc -l < "$txt" 2>/dev/null || echo 0) hits=$nhits"
  log "   [$label] --- hits (head -40) ---"
  grep -inE "$RE" "$txt" 2>/dev/null | head -40 | sed 's/^/   | /' | tee -a "$LOG"
  log "   [$label] --- contexto dos 10 primeiros hits (-B2 -A2) ---"
  grep -inE "$RE" "$txt" 2>/dev/null | head -10 | cut -d: -f1 | while read -r ln; do
    sed -n "$(( ln-2 > 0 ? ln-2 : 1 )),$(( ln+2 ))p" "$txt" | sed 's/^/   > /'
    printf '   ---\n'
  done | tee -a "$LOG"
}

# --- descoberta de PDFs na biblioteca ---------------------------------------
PAGE_URL="https://rotaverdegoias.com.br/institucional_apresentacao/"
PAGE="$OUT/page.html"
pcode=$(curl -sL -A "$UA" --max-time 60 -o "$PAGE" -w '%{http_code}' "$PAGE_URL" 2>/dev/null) || pcode=000
log "## biblioteca: $PAGE_URL => http=$pcode bytes=$(stat -c%s "$PAGE" 2>/dev/null || echo 0)"

: > "$OUT/links.txt"
if [ "$pcode" = "200" ]; then
  grep -oiE 'href="[^"]+\.(pdf|zip)[^"]*"' "$PAGE" \
    | sed -E 's/^href="//; s/"$//; s#^https?://web\.archive\.org/web/[0-9]+/##' \
    | sort -u > "$OUT/links.txt"
fi

# fallback: links conhecidos da biblioteca (wayback 20261209043455)
if [ ! -s "$OUT/links.txt" ]; then
  log "## scraping da página falhou — usando lista fallback"
  cat > "$OUT/links.txt" <<'EOF'
https://rotaverdegoias.com.br/wp-content/uploads/2026/11/NOVO-TR-PRODUTO-E1-Revisado-17.11.2026.pdf
https://rotaverdegoias.com.br/wp-content/uploads/2026/11/Anexo-q-Minuta-de-Contrato-Verificador-OIA-Produdo-E1.pdf
https://rotaverdegoias.com.br/wp-content/uploads/2026/11/CADERNO-DE-ESCLARECIMENTOS-11.11.2026.pdf
https://rotaverdegoias.com.br/wp-content/uploads/2026/11/CADERNO-DE-ESCLARECIMENTOS-17.11.2026-2a-RODADA.pdf
https://rotaverdegoias.com.br/wp-content/uploads/2026/10/Anexos.zip
EOF
fi

# bônus: busca na media library do WP (anexo/contrato/verificador/trafego/OIA)
for q in anexo contrato verificador trafego OIA; do
  curl -sL -A "$UA" --max-time 40 "https://rotaverdegoias.com.br/wp-json/wp/v2/media?search=${q}&per_page=50&_fields=source_url" -o "$OUT/media_${q}.json" 2>/dev/null || true
done
cat "$OUT"/media_*.json 2>/dev/null | python3 -c '
import sys, re, json
data = sys.stdin.read()
seen = set()
for m in re.finditer(r"\{[^{}]*\}", data):
    try:
        u = json.loads(m.group(0)).get("source_url", "")
    except Exception:
        continue
    if re.search(r"\.pdf(\?|$)", u, re.I) and u not in seen:
        seen.add(u); print(u)
' >> "$OUT/links.txt" 2>/dev/null || true
sort -u "$OUT/links.txt" -o "$OUT/links.txt"
log "## total de urls a minerar: $(wc -l < "$OUT/links.txt")"
cat "$OUT/links.txt" | tee -a "$LOG"

# --- mineração ---------------------------------------------------------------
n=0; ndone=0
while read -r url; do
  [ -z "$url" ] && continue
  n=$((n+1))
  base=$(basename "${url%%\?*}" | tr -c 'A-Za-z0-9._-' '_' | cut -c1-60)
  label=$(printf '%02d' "$n")_"$base"
  dest="$OUT/$label"
  case "$url" in
    *.zip*)
      zcode=$(curl -sL -A "$UA" --max-time 120 -o "$dest.zip" -w '%{http_code}' "$url" 2>/dev/null) || zcode=000
      zsize=$(stat -c%s "$dest.zip" 2>/dev/null || echo 0)
      log ""
      log "== $base (ZIP) => $zsize $zcode"
      if [ "$zcode" = "200" ]; then
        mkdir -p "$dest.d"
        unzip -o -q "$dest.zip" -d "$dest.d" 2>>"$LOG" || log "   (unzip falhou)"
        inner=$(find "$dest.d" -iname '*.pdf' | sort)
        log "   pdfs internos: $(printf '%s\n' "$inner" | grep -c . || true)"
        printf '%s\n' "$inner" | while read -r p; do
          [ -z "$p" ] && continue
          mine_pdf "$p" "$(basename "$p")"
        done
      fi
      ;;
    *)
      code=$(curl -sL -A "$UA" --max-time 120 -o "$dest.pdf" -w '%{http_code}' "$url" 2>/dev/null) || code=000
      size=$(stat -c%s "$dest.pdf" 2>/dev/null || echo 0)
      log ""
      log "== $base => $size $code"
      if [ "$code" = "200" ] && [ "$size" -gt 500 ]; then
        mine_pdf "$dest.pdf" "$base"
        ndone=$((ndone+1))
      else
        log "   (pulado: http=$code size=$size)"
        head -c 200 "$dest.pdf" 2>/dev/null | tr '\n' ' ' | sed 's/^/   head: /' | tee -a "$LOG"
      fi
      ;;
  esac
  [ "$ndone" -ge "$MAXPDF" ] && { log "## cap MAXPDF=$MAXPDF atingido"; break; }
done < "$OUT/links.txt"

log ""
log "## RESUMO"
log "## pdfs minerados com sucesso: $ndone"
log "## resumo de downloads:"
grep '^== ' "$LOG"