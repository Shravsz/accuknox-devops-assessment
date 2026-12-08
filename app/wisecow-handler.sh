#!/usr/bin/env bash
# Production HTTP adapter for the unchanged upstream Wisecow fortune+cowsay app.
set -euo pipefail

IFS= read -r request_line || exit 0
while IFS= read -r header; do
  [[ -z "$header" || "$header" == $'\r' ]] && break
done

if [[ "$request_line" == 'GET /healthz '* ]]; then
  content_type='text/plain; charset=utf-8'
  body='ok'
elif [[ "$request_line" == 'GET '* ]]; then
  content_type='text/html; charset=utf-8'
  wisdom="$(fortune)"
  cow="$(cowsay "$wisdom")"
  cow="${cow//&/&amp;}"
  cow="${cow//</&lt;}"
  cow="${cow//>/&gt;}"
  body="<pre>${cow}</pre>"
else
  content_type='text/plain; charset=utf-8'
  body='Method Not Allowed'
  printf 'HTTP/1.1 405 Method Not Allowed\r\n'
  printf 'Allow: GET\r\n'
  printf 'Content-Type: %s\r\n' "$content_type"
  printf 'Content-Length: %s\r\n' "${#body}"
  printf 'Connection: close\r\n\r\n%s' "$body"
  exit 0
fi

printf 'HTTP/1.1 200 OK\r\n'
printf 'Content-Type: %s\r\n' "$content_type"
printf 'Content-Length: %s\r\n' "$(printf '%s' "$body" | wc -c)"
printf 'Connection: close\r\n\r\n%s' "$body"
