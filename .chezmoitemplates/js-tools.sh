{{ includeTemplate "node-trust-env.sh" . }}
ensure_node() {
{{ if .preferBrew -}}
  if command -v brew >/dev/null 2>&1; then
    if ! command -v node >/dev/null 2>&1; then
      brew install node
    fi
    return
  fi
{{ end -}}
  ensure_nvm
  nvm install --lts
  nvm alias default 'lts/*'
}

ensure_bun() {
  if command -v bun >/dev/null 2>&1; then
    return
  fi
{{ if .preferBrew -}}
  if command -v brew >/dev/null 2>&1; then
    brew install bun
    return
  fi
{{ end -}}
  install_from_script bun https://bun.com/install
}

install_js_tool() {
  local executable="$1" package="$2" brew_formula="${3:-}"
  if command -v "$executable" >/dev/null 2>&1; then
    return
  fi
{{ if .preferBrew -}}
  if [[ -n "$brew_formula" ]] && command -v brew >/dev/null 2>&1; then
    brew install "$brew_formula"
    return
  fi
{{ end -}}
  ensure_bun
  bun add -g "$package"
}
