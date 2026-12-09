#!/usr/bin/env bash
# RVG pdfmine2 — 2º passe: extração de seções + filtro de ruído (domínio/sinalização)
# Foco: Free Flow (Contrato 19.5 / PER 3.4.5.2), Verificador OIA (Contrato cap.9 / TR), tempo real (15.2/15.3/19.4.6)
set -u
export LC_ALL=C.UTF-8

UA="Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36 rvg-poc-pdfmine2/1.0"
OUT=/tmp/pdfmine2
LOG="$OUT/summary.txt"
mkdir -p "$OUT"
: > "$LOG"

log() { printf '%s\n' "$@" | tee -a "$LOG"; }

RE2='free.?flow|livre passagem|tempo real|pórtico|portico|verificad|verificaç|independente|\bOIA\b|\bOCR\b|leitura|câmera|camera|sensor|telemetria|\bSAGT\b|\bSAT\b|\bDAI\b|\bCFTV\b|arrecada|desacelera|cancela|barreira|sem parada|antena|\bEBT\b|etiqueta|monitoramento|tráfego|fluxo'

# remove ruído: domínio do site + sinalização vertical (placas de traffic signs)
nofix() { grep -viE 'www\.rotaverdegoias|rotaverdegoias\.com|placas? de (regulamenta|sinaliza|advert|identifica|indicativa|marco|serviço|servi|pr[ée]-sinaliza|confirma|quilom|indicad)|balizador|delineador|marcas? (de canaliza|vias)|defensas|antiofuscante|barreira acústica|barreiras acústicas'; }

hits() { # $1=txt  $2=max
  grep -inE "$RE2" "$1" 2>/dev/null | nofix | head -"${2:-40}" | sed 's/^/  # /' | tee -a "$LOG"
}

around() { # $1=txt $2=regex $3=max-ocorr $4=linhas-antes $5=linhas-depois
  local f="$1" re="$2" mx="$3" pb="$4" pa="$5"
  grep -nE "$re" "$f" 2>/dev/null | head -"$mx" | cut -d: -f1 | while read -r ln; do
    local s=$(( ln-pb > 0 ? ln-pb : 1 ))
    local e=$(( ln+pa ))
    sed -n "${s},${e}p" "$f" | sed 's/^/  | /' | tee -a "$LOG"
    printf '  ~~~\n' | tee -a "$LOG"
  done
}

to_txt() { # $1=pdf -> imprime caminho do txt
  local f="$1" t="${1%.pdf}.txt"
  pdftotext -layout "$f" "$t" 2>>"$LOG" && printf '%s' "$t"
}

if ! command -v pdftotext >/dev/null 2>&1; then
  sudo apt-get update -y >/dev/null 2>&1 || true
  sudo apt-get install -y poppler-utils unzip >/dev/null 2>&1 || true
fi

dl() { # $1=url $2=dest
  local code
  code=$(curl -sL -A "$UA" --max-time 120 -o "$2" -w '%{http_code}' "$1" 2>/dev/null) || code=000
  printf '%s %s' "$code" "$(stat -c%s "$2" 2>/dev/null || echo 0)"
}

B="https://rotaverdegoias.com.br/wp-content/uploads"

log "########## 1) Anexo Q — Minuta de Contrato Verificador OIA (Produto E1)"
r=$(dl "$B/2026/11/Anexo-q-Minuta-de-Contrato-Verificador-OIA-Produdo-E1.pdf" "$OUT/anexoq.pdf")
log "== anexoq => $r"
t=$(to_txt "$OUT/anexoq.pdf") && {
  log "--- OBJETO/SERVIÇOS (ao redor de 'OBJETO|Serviços:') ---"
  around "$t" 'OBJETO|Serviços t[ée]cnicos|serviços técnicos' 3 1 18
  log "--- hits filtrados ---"
  hits "$t" 40
}

log ""
log "########## 2) NOVO TR PRODUTO E1 (rev. 17.11.2026)"
r=$(dl "$B/2026/11/NOVO-TR-PRODUTO-E1-Revisado-17.11.2026.pdf" "$OUT/tr.pdf")
log "== novo-tr => $r"
t=$(to_txt "$OUT/tr.pdf") && {
  log "--- primeiras 60 linhas (cabeçalho/objeto) ---"
  head -60 "$t" | sed 's/^/  | /' | tee -a "$LOG"
  log "--- OBJETO/ESCOPo ---"
  around "$t" '[Oo]bjeto|[Ee]scopo' 3 1 20
  log "--- hits filtrados ---"
  hits "$t" 40
}

log ""
log "########## 3) Anexos.zip — internos"
r=$(dl "$B/2026/10/Anexos.zip" "$OUT/anexos.zip")
log "== anexos.zip => $r"
if echo "$r" | grep -q '^200'; then
  mkdir -p "$OUT/z"
  unzip -o -q "$OUT/anexos.zip" -d "$OUT/z" 2>>"$LOG"
  find "$OUT/z" -iname '*.pdf' | sort | tee -a "$LOG"
fi

log ""
log "########## 3a) a. Contrato de Concessão — seções-chave"
CT=$(find "$OUT/z" -iname 'a.*Contrato*.pdf' | head -1)
if [ -n "$CT" ]; then
  t=$(to_txt "$CT") && {
    log "--- (xcix) Free Flow / (cvii) Verificador definições ---"
    around "$t" '\(xcix\)|\(cvii\)' 2 0 6
    log "--- cap. 9 VERIFICADOR (9.1 em diante) ---"
    around "$t" '^9(\.|\s)+Verificador|9\.1\s' 2 0 45
    log "--- 9.10 escopo do Verificador ---"
    around "$t" '9\.10' 2 0 45
    log "--- 15.2/15.3 monitoramento + tempo real ---"
    around "$t" '15\.2\s|15\.3' 4 0 22
    log "--- 19.4.6 compartilhamento tempo real ---"
    around "$t" '19\.4\.6' 2 0 12
    log "--- 19.5 Sistema Free Flow ---"
    around "$t" '19\.5\s|19\.5$|Sistema de Livre Passagem' 4 0 50
    log "--- 'tempo real' grep -B3 -A6 ---"
    grep -B3 -A6 -in 'tempo real' "$t" | head -60 | sed 's/^/  | /' | tee -a "$LOG"
  }
fi

log ""
log "########## 3b) b1. PER I — sistemas de tráfego/pedágio"
PER=$(find "$OUT/z" -iname 'b1.*PER*.pdf' | head -1)
if [ -n "$PER" ]; then
  t=$(to_txt "$PER") && {
    log "--- 3.4.5.2 Sistema Free Flow (corpo) ---"
    around "$t" '3\.4\.5\.2|Sistema Free Flow|Sistema de Livre Passagem' 4 1 70
    log "--- SAGT / SAT / DAI / CFTV (corpo) ---"
    around "$t" 'SAGT|Sistema de Anál.is.e de Tráfego|Detecção Automática de Incidentes|Circuito Fechado de TV' 8 1 25
    log "--- 'tempo real' grep -B3 -A6 ---"
    grep -B3 -A6 -in 'tempo real' "$t" | head -80 | sed 's/^/  | /' | tee -a "$LOG"
    log "--- hits filtrados (pórtico/cobrança/desaceleração etc) ---"
    hits "$t" 40
  }
fi

log ""
log "########## 3c) c. Verificador — Perguntas Frequentes (dump 160 linhas)"
FAQ=$(find "$OUT/z" -iname 'c.*Verificador*.pdf' | head -1)
if [ -n "$FAQ" ]; then
  t=$(to_txt "$FAQ") && { head -160 "$t" | sed 's/^/  | /' | tee -a "$LOG"; }
fi

log ""
log "########## 3d) d. TR ANTT Verificador (SEI 33098349)"
TRD=$(find "$OUT/z" -iname 'd.*Verificador*.pdf' | head -1)
if [ -n "$TRD" ]; then
  t=$(to_txt "$TRD") && {
    log "--- OBJETO ---"
    around "$t" '[Oo]bjeto' 3 1 20
    log "--- hits filtrados ---"
    hits "$t" 40
    log "--- 'tempo real|tráfego' contextos ---"
    grep -B2 -A4 -inE 'tempo real|tráfego' "$t" | head -60 | sed 's/^/  | /' | tee -a "$LOG"
  }
fi

log ""
log "########## 3e) e. PORTARIA SUROD 69/2026"
POR=$(find "$OUT/z" -iname 'e.*PORTARIA*.pdf' | head -1)
if [ -n "$POR" ]; then
  t=$(to_txt "$POR") && { hits "$t" 30; around "$t" '[Vv]erificador' 3 2 12; }
fi

log ""
log "########## 3f) m. NOTA INFORMATIVA SEI 1024-2026"
NOT=$(find "$OUT/z" -iname 'm.*NOTA*.pdf' | head -1)
if [ -n "$NOT" ]; then
  t=$(to_txt "$NOT") && { hits "$t" 25; }
fi

log ""
log "########## 4) Cadernos de esclarecimentos (3 docs)"
for u in "2026/11/CADERNO-DE-ESCLARECIMENTOS-11.11.2026.pdf" "2026/11/CADERNO-DE-ESCLARECIMENTOS-17.11.2026-2a-RODADA.pdf" "2026/11/Caderno_Esclarecimentos_RotaVerdeGoiais.pdf"; do
  n=$(basename "$u")
  r=$(dl "$B/$u" "$OUT/$n")
  log "== $n => $r"
  t=$(to_txt "$OUT/$n") && { hits "$t" 30; }
done

log ""
log "########## 5) Revistas com mais hits (Ed-8, Ed-9-maio, Ed-11)"
for u in "2026/06/Revista-Rota-Verde-Goias-Ed-8-Maio-2026.pdf" "2026/06/Revista-Rota-Verde-Goias-Ed-9-Maio-2026-Web-V2.pdf" "2026/11/Revista-Rota-Verde-Goias-Ed-11-AgostoSetembro.pdf"; do
  n=$(basename "$u")
  r=$(dl "$B/$u" "$OUT/$n")
  log "== $n => $r"
  t=$(to_txt "$OUT/$n") && { hits "$t" 20; }
done

log ""
log "## FIM pdfmine2"