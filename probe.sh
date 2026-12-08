#!/usr/bin/env bash
# Probe v5 - o que deixa passar? Matriz de UA/cliente contra search-states (que o archive pegou 200)
set -u
API="https://api.rotaverdegoias.com.br"
B="/portal/commons-wsapi/user/search-states"
hit(){
  local label="$1"; shift
  local out
  out=$(curl -s -o /tmp/x.txt -w '%{http_code} %{size_download}' --max-time 12 "$@" 2>/dev/null)
  echo "== $label => $out"
  head -c 120 /tmp/x.txt | tr '\n' ' '; echo
}
hit "sem-A (curl default)"   "$API$B"
hit "ia-archiver"            "$API$B" -A "ia-archiver (Free your information!)"
hit "ia-archiver2"           "$API$B" -A "ArchiveTeam ArchiveBot/20200101.1"
hit "wget"                   "$API$B" -A "Wget/1.21.3"
hit "python-requests"        "$API$B" -A "python-requests/2.31.0"
hit "go-http"                "$API$B" -A "Go-http-client/2.0"
hit "java"                   "$API$B" -A "Java/17.0.8"
hit "browser (controle)"     "$API$B" -A "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0.0.0 Safari/537.36"
hit "sem-UA-denovo"          "$API$B" -H "User-Agent:"
echo "### http/1.1 forçado (sem-A)"
curl -s -o /tmp/x.txt -w 'h1 => %{http_code} %{size_download}\n' --http1.1 --max-time 12 "$API$B"
head -c 120 /tmp/x.txt; echo
echo "### mesmo matriz no highway/ (que deu 520 pro archive)"
hit "hwy sem-A"   "$API/portal/commons-wsapi/highway/"
hit "hwy ia-arch" "$API/portal/commons-wsapi/highway/" -A "ia-archiver (Free your information!)"
echo "### alerts + search-plate sem-A"
hit "alerts" "$API/portal/commons-wsapi/list-active-highway-alerts"
hit "alerts-u" "$API/portal/user-wsapi/list-active-highway-alerts"
hit "plate-q" "$API/portal/commons-wsapi/user/search-plate?plate=ABC1D23"