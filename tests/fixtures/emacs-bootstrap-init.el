;;; emacs-bootstrap-init.el --- Bootstrap boundary fixture -*- lexical-binding: t; -*-
(load (or (getenv "PROFILE_POLICY_PROBE") (error "Set PROFILE_POLICY_PROBE")) nil t)
(defun elpaca-update-menus () nil)
(defun elpaca-wait () nil)
