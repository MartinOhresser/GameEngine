#!/usr/bin/env bash
# Local equivalent of the CI jobs: format, builds with tests, sanitizers and clang-tidy. Run it
# before opening a pull request. It checks what the branch changes, and nothing else
# (scripts/what_changed.py says what that is):
#   - text only: the format, the modules and the skills;
#   - a game: one Release build, that game validated and its short scenarios played;
#   - a module or the engine: the Debug, Release and sanitizer builds with the unit tests, the short
#     scenarios of the games it may change (in Release), and clang-tidy on what changed.
#
# Usage: ./scripts/check.sh              what the branch changes, committed or not
#        CHECK=all ./scripts/check.sh    everything, the long scenarios too: once the features of a
#                                        batch are all there, before a milestone or a release
# Overrides: CXX (default g++), CLANG_FORMAT (default clang-format), CHECK_BASE (origin/dev by
# default: what the branch is compared with), SCENARIOS=all (the long scenarios of the games
# played too), TIDY (all or changed: as CHECK by default, see scripts/tidy_changed.sh).
set -euo pipefail

cd "$(dirname "$0")/.."

CXX="${CXX:-g++}"
CLANG_FORMAT="${CLANG_FORMAT:-clang-format}"
CHECK="${CHECK:-changed}"
CHECK_BASE="${CHECK_BASE:-${TIDY_BASE:-origin/dev}}"
TIDY="${TIDY:-$CHECK}"

python3 scripts/what_changed.py --test
if [ "$CHECK" = all ]; then
  said="$(python3 scripts/what_changed.py --all)"
else
  said="$(python3 scripts/what_changed.py "$CHECK_BASE")"
fi
value() { sed -n "s/^$1=//p" <<< "$said"; }
code="$(value code)"
build="$(value build)"
read -ra games <<< "$(value games)"
read -ra models <<< "$(value models)"
read -ra kits <<< "$(value kits)"
echo "==> what changed: code=$code, games: ${games[*]:-none}"

echo "==> format"
git ls-files -co --exclude-standard '*.cpp' '*.hpp' \
  | grep -v '/gen/' \
  | xargs --no-run-if-empty "$CLANG_FORMAT" --dry-run --Werror

echo "==> modules"
python3 scripts/check_modules.py
echo "==> skills"
python3 scripts/check_skills.py
if python3 -c "import numpy" 2> /dev/null; then
  for kit in "${kits[@]}"; do
    echo "==> $kit"
    python3 -m unittest discover -q -s "tools/$kit/tests"
  done
  for game in "${models[@]}"; do
    [ -d "games/$game/tools/models/tests" ] || continue
    echo "==> the models of $game"
    python3 -m unittest discover -q -s "games/$game/tools/models/tests"
  done
fi

if [ "$build" != true ]; then
  echo "All checks passed (nothing to build)."
  exit 0
fi

presets=(release)
[ "$code" = true ] && presets=(dev release asan)
for preset in "${presets[@]}"; do
  echo "==> ${preset}"
  cmake --preset "$preset" -DCMAKE_CXX_COMPILER="$CXX" > /dev/null
  cmake --build --preset "$preset"
  # The games are played in Release, by far the fastest; the other builds run the unit tests.
  skip='^scenarios_'
  if [ "$preset" = release ] || [ "$CHECK" = all ]; then
    skip="$(value skip_scenarios)"
  fi
  # The long scenarios take minutes in Release, hours in the others.
  if [ "${SCENARIOS:-}" = all ] || { [ "$CHECK" = all ] && [ "$preset" = release ]; }; then
    ctest --preset "$preset" -E "$skip"
  else
    GE_QUICK_SCENARIOS=1 ctest --preset "$preset" -E "$skip"
  fi
done

gectl="./build/${presets[0]}/tools/gectl"
echo "==> generated code is up to date"
"$gectl" generate --check
"$gectl" schema --check

echo "==> games are valid"
for game in "${games[@]}"; do
  "$gectl" validate "games/$game/game.json"
done
"$gectl" validate tools/launcher/game.json

if [ "$code" != true ]; then
  echo "All checks passed."
  exit 0
fi

if [ "$TIDY" = changed ]; then
  echo "==> tidy (what the branch changes)"
  ./scripts/tidy_changed.sh "$CHECK_BASE"
else
  echo "==> tidy"
  cmake --preset tidy > /dev/null
  cmake --build --preset tidy
fi

echo "All checks passed."
