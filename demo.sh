#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
export XDG_STATE_HOME="$tmp/state"
git init -q "$tmp/demo"
printf 'demo\n' > "$tmp/demo/catalog.txt"
python3 "$here/devir.py" --repo "$tmp/demo" note \
  --goal "Fix narrow-screen catalog layout" \
  --done "Constrained product cards to the viewport" \
  --next "Verify the cart at 390 px before publishing"
python3 "$here/devir.py" --repo "$tmp/demo" capture
python3 "$here/devir.py" --repo "$tmp/demo" show
