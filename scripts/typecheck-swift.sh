#!/usr/bin/env bash
# Build every Swift package in evals/ and examples/ for the iOS Simulator.
# Needs macOS with Xcode. Fixtures with seeded defects must still compile.
set -euo pipefail

cd "$(dirname "$0")/.."
status=0
while IFS= read -r manifest; do
  dir="$(dirname "$manifest")"
  scheme="$(cd "$dir" && xcodebuild -list -json | python3 -c 'import json,sys; d=json.load(sys.stdin); print((d.get("workspace") or d.get("project"))["schemes"][0])')"
  echo "==> $dir ($scheme)"
  if ! (cd "$dir" && xcodebuild -quiet -scheme "$scheme" -destination 'generic/platform=iOS Simulator' -derivedDataPath "${TMPDIR:-/tmp}/typecheck-swift/$scheme" build); then
    echo "FAILED: $dir"
    status=1
  fi
done < <(find evals examples -name Package.swift -not -path '*/.build/*' | sort)
exit "$status"
