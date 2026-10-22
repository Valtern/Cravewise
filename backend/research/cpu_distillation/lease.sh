#!/usr/bin/env bash
# Local process remains responsible for cleanup while separate CLI calls run stages.
set -eu
session=cravewise-student-a100-20261022
colab="${CRAVEWISE_COLAB_BIN:-$HOME/.local/bin/colab}"
cleanup() {
  exit_status=$?
  trap - EXIT
  "$colab" --auth oauth2 stop -s "$session" || exit_status=1
  "$colab" --auth oauth2 sessions || exit_status=1
  "$colab" --auth oauth2 usage || exit_status=1
  exit "$exit_status"
}
trap cleanup EXIT
trap 'exit 130' INT TERM HUP
"$colab" --auth oauth2 sessions
"$colab" --auth oauth2 usage
"$colab" --auth oauth2 new -s "$session" --gpu A100
echo 'LEASE_READY: maximum 45 minutes; send quit to release immediately.'
if IFS= read -r -t 2700 command; then
  test "$command" = quit
fi
