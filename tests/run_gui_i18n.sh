#!/bin/sh
# Run tests/freecad_gui_i18n.py with FreeCAD's language set to Swedish in a
# throwaway user config (renders/i18n/user.cfg, passed with -u; system
# config with -s), so the real FreeCAD settings are never read or written.
#   tests/run_gui_i18n.sh                      local flatpak, memory capped
#   tests/run_gui_i18n.sh ./squashfs-root/usr/bin/freecad    (CI, on xvfb)
set -e
repo=$(cd "$(dirname "$0")/.." && pwd)
dir="$repo/renders/i18n"
rm -rf "$dir"
mkdir -p "$dir"
cat > "$dir/user.cfg" <<'CFG'
<?xml version="1.0" encoding="UTF-8" standalone="no" ?>
<FCParameters>
  <FCParamGroup Name="Root">
    <FCParamGroup Name="BaseApp">
      <FCParamGroup Name="Preferences">
        <FCParamGroup Name="General">
          <FCText Name="Language">Swedish</FCText>
        </FCParamGroup>
      </FCParamGroup>
    </FCParamGroup>
  </FCParamGroup>
</FCParameters>
CFG
if [ $# -eq 0 ]; then
    set -- "$repo/tests/run_freecad.sh" --gui
fi
exec "$@" -u "$dir/user.cfg" -s "$dir/system.cfg" "$repo/tests/freecad_gui_i18n.py"
