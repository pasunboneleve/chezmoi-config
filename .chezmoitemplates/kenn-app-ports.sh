# Kenn is optional; preserve its existing configuration.
# Update only the requested port in Kenn's existing TOML section.
set_kenn_app_port() {
  local app="$1" port="$2"
  local config="${KENN_HOME:-$HOME/.kenn}/config.toml"
  local output
  [[ -f "$config" ]] || return 0
  output="$(mktemp "${config}.XXXXXX")"
  if ! awk -v app="$app" -v port="$port" '
    function finish() {
      if (active && !written) print "port = " port
    }
    /^[[:space:]]*\[/ {
      finish()
      header = $0
      sub(/[[:space:]]+#.*$/, "", header)
      gsub(/[[:space:]]/, "", header)
      active = (header == "[apps." app "]")
      if (active) found = 1
      written = 0
    }
    active && /^[[:space:]]*port[[:space:]]*=/ {
      if (!written) print "port = " port
      written = 1
      next
    }
    { print }
    END {
      finish()
      if (!found) {
        print ""
        print "[apps." app "]"
        print "port = " port
      }
    }
  ' "$config" > "$output"; then
    rm -f "$output"
    return 1
  fi
  if cmp -s "$config" "$output"; then
    rm -f "$output"
  else
    mv "$output" "$config"
    kenn_config_changed=true
  fi
}

kenn_config_changed=false

restart_kenn_if_changed() {
  if [[ "$kenn_config_changed" == true ]] && command -v kenn >/dev/null 2>&1; then
    kenn daemon restart || echo "WARNING: restart Kenn manually to reload app ports." >&2
  fi
}
