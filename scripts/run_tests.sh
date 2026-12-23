#!/usr/bin/env bash
# Run the four backend suites in parallel, each against its own database.
cd "$(dirname "$0")/.." || exit 1
export PYTHONPATH="backend" PYTHONUTF8=1
logs=$(mktemp -d)
pids=()
suites=(unit security integration evaluation)
for suite in "${suites[@]}"; do
  python -m pytest "backend/tests/$suite" --no-header --tb=short -p no:cacheprovider "$@" \
    >"$logs/$suite" 2>&1 &
  pids+=($!)
done
status=0
for i in "${!suites[@]}"; do
  wait "${pids[$i]}" || { status=1; grep -v '^{' "$logs/${suites[$i]}"; }
  printf '%-12s %s\n' "${suites[$i]}" "$(grep -E '(passed|failed|error).* in ' "$logs/${suites[$i]}" | tail -1)"
done
rm -r "$logs"
exit $status
