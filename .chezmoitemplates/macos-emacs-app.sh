stable_emacs_plus_formula() {
  local tap=d12frosted/emacs-plus
  local repository alias_target formula
  repository="$(brew --repository "$tap")" || return 1
  alias_target="$(readlink "$repository/Aliases/emacs-plus")" || return 1
  formula="${alias_target##*/}"
  case "$formula" in
    emacs-plus@[0-9]*.rb) printf '%s/%s\n' "$tap" "${formula%.rb}" ;;
    *) return 1 ;;
  esac
}

find_emacs_plus_app() {
  local formula
  local prefix cellar app
  command -v brew >/dev/null 2>&1 || return 1
  formula="$(stable_emacs_plus_formula)" || return 1
  if prefix="$(brew --prefix "$formula" 2>/dev/null)" &&
      [[ -x "$prefix/Emacs.app/Contents/MacOS/Emacs" ]]; then
    printf '%s\n' "$prefix/Emacs.app"
    return
  fi
  cellar="$(brew --cellar "$formula" 2>/dev/null)" || return 1
  for app in "$cellar"/*/Emacs.app; do
    if [[ -x "$app/Contents/MacOS/Emacs" ]]; then
      printf '%s\n' "$app"
      return
    fi
  done
  return 1
}
