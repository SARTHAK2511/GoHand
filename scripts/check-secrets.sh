#!/usr/bin/env bash
# Quick tracked-tree scan for keys, bearer tokens and absolute home paths. Exit 1 on any hit.
set -u
cd "$(dirname "$0")/.." || exit 2
pat='sk-[A-Za-z0-9_-]{20,}|sk-ant-[A-Za-z0-9_-]{10,}|Bearer [A-Za-z0-9._-]{30,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{30}|ghp_[A-Za-z0-9]{30,}|/Users/[a-z][a-z0-9._-]+/|/home/[a-z][a-z0-9._-]+/'
if git grep -I -n -E "$pat" -- . ':!scripts/check-secrets.sh'; then echo "possible secret or personal path found" >&2; exit 1; fi
echo ok
