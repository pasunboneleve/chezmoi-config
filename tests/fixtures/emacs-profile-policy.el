;;; emacs-profile-policy.el --- Exercise generated policy -*- lexical-binding: t; -*-
(require 'cl-lib)
(load (or (getenv "PROFILE_POLICY_FILE") (error "Set PROFILE_POLICY_FILE")) nil t)
;; Define the consumer after policy loading, as actual editor startup does.
(defun be/ensure-tool (_executable &rest _)
  be/allow-tool-installation)
(dolist (tool '("hx" "hxs" "bhc" "ghcup" "ghc" "cabal" "stack" "haskell-language-server-wrapper" "fourmolu" "@ghcup"))
  (when (be/ensure-tool tool) (error "Haskell install allowed: %s" tool)))
(when (be/ensure-tool 'stack) (error "Symbol-valued Haskell tool allowed"))
(dolist (tool '("node" "uv" "pyright-langserver" "tinymist" "rustup"))
  (unless (be/ensure-tool tool) (error "Ordinary tool disabled: %s" tool)))
(unless be/allow-tool-installation (error "Policy leaked its temporary binding"))
(princ "Generated policy preserves ordinary tools and excludes Haskell\n")
