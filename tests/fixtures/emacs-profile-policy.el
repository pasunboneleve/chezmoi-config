;;; emacs-profile-policy.el --- Exercise generated policy -*- lexical-binding: t; -*-
(require 'cl-lib)
(load (or (getenv "PROFILE_POLICY_FILE") (error "Set PROFILE_POLICY_FILE")) nil t)
;; Define the consumer after policy loading, as actual editor startup does.
(defun be/ensure-tool (_executable &rest _)
  be/allow-tool-installation)
(defvar be/test-haskell-allowed
  (not (equal (getenv "PROFILE_EXPECT_HASKELL") "blocked")))
(dolist (tool '("hx" "hxs" "bhc" "ghcup" "ghc" "cabal" "stack" "haskell-language-server-wrapper" "fourmolu" "@ghcup"))
  (unless (eq (not (null (be/ensure-tool tool))) be/test-haskell-allowed)
    (error "Wrong Haskell provisioning policy for %s" tool)))
(unless (eq (not (null (be/ensure-tool 'stack))) be/test-haskell-allowed)
  (error "Wrong symbol-valued Haskell provisioning policy"))
(dolist (tool '("node" "uv" "pyright-langserver" "tinymist" "rustup"))
  (unless (be/ensure-tool tool) (error "Ordinary tool disabled: %s" tool)))
(unless be/allow-tool-installation (error "Policy leaked its temporary binding"))
(princ "Generated policy preserves ordinary tools and applies Haskell selection\n")
