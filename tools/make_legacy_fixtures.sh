#!/bin/sh
# Regenerate the backward compatibility fixtures in tests/data: for each
# old commit, a git worktree in .refs/wt/, FreeCAD (memory capped, via
# tests/run_freecad.sh) saving one document with that version's Boxes.
# Run one at a time; see tools/make_legacy_fixture.py. Arguments: only
# those commits (default all).
set -e
repo=$(cd "$(dirname "$0")/.." && pwd)
cd "$repo"
mkdir -p .refs/wt tests/data
# commit before the change it tests, and extra Boxes (style, kwargs)
only=" $* "
while read -r sha extras; do
    [ "$only" = "  " ] || case "$only" in *" $sha "*) ;; *) continue ;; esac
    wt=.refs/wt/$sha
    [ -d "$wt" ] || git worktree add --detach "$wt" "$sha" >/dev/null
    cp tools/make_legacy_fixture.py "$wt/"
    printf '{"commit": "%s", "extras": %s}\n' "$sha" "${extras:-[]}" > "$wt/fixture_job.json"
    out=$(tests/run_freecad.sh "$wt/make_legacy_fixture.py" 2>&1)
    echo "$out" | grep -q PAPERFOLD-FIXTURE-OK || { echo "$out"; exit 1; }
    cp "$wt/legacy_$sha.FCStd" tests/data/
    echo "tests/data/legacy_$sha.FCStd"
done <<'LIST'
95e8963 [["0201", {"joint_side": "outside"}], ["A20.20.03.01", {"dust_flap_clearance": 0.8, "tuck_side_clearance": 0.3}]]
56005ad
aeef340
9508a89 [["0711", {"crash_corner_clearance": 6}]]
9f6ae42 [["0427", {"lock_tab_count": 2}], ["0426", {}], ["0421", {"lock_tab_count": 1}]]
da56c73
0f1625c [["0215", {"tuck_corner": 5}]]
7fb612d [["0427", {"ear_length": 80}], ["0427", {"edition": "2007"}], ["0421", {"ear_length": 70}], ["0427.1", {"lid_wall_ear_length": 60}], ["0711", {"edition": "2007"}], ["0711", {"crash_b_depth": 120}]]
95db444 [["0427", {"lid_flap_length": 40}], ["0427", {"edition": "2007"}], ["0427.1", {"lid_flap_taper": 5}]]
8026c13 [["0201", {}, [300, 200, 150, 7]], ["0201", {"joint_gap": 5}, [300, 200, 150, 7]], ["0200", {}, [400, 250, 200, 6]], ["0203", {}, [300, 200, 150, 7]], ["0203", {}, [300, 296, 150, 4]], ["0203", {"inner_flap_length": 290}, [300, 296, 150, 4]], ["0215", {}, [300, 200, 150, 7]], ["0216", {}, [300, 200, 150, 7]], ["0320", {}, [300, 200, 150, 7]], ["0711", {}, [300, 200, 150, 7]], ["0201", {}, [200, 300, 150, 4]], ["0711", {}, [200, 300, 150, 4]]]
LIST
