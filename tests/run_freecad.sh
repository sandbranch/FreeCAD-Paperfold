#!/bin/sh
# Run one FreeCAD script under a 2 GB memory cap (other jobs share the box).
#   tests/run_freecad.sh tests/freecad_feature_check.py        headless
#   tests/run_freecad.sh --gui tests/freecad_gui_taskpanel.py   GUI on xvfb
# Run one at a time. Headless scripts print a PAPERFOLD-...-OK marker on
# stdout; GUI scripts log to renders/*.log.
#
# Unless the arguments already give a user config (-u), FreeCAD runs on a
# fresh throwaway user and system config in renders/fccfg/, so the real
# FreeCAD settings are never read or written.
cap="systemd-run --user --scope -q -p MemoryMax=2G -p MemorySwapMax=0 timeout 300"
repo=$(cd "$(dirname "$0")/.." && pwd)
gui=0
if [ "$1" = "--gui" ]; then
    gui=1
    shift
fi
case " $* " in
    *" -u "*) ;;
    *)
        cfg="$repo/renders/fccfg"
        rm -rf "$cfg"
        mkdir -p "$cfg"
        set -- -u "$cfg/user.cfg" -s "$cfg/system.cfg" "$@"
        ;;
esac
if [ $gui = 1 ]; then
    exec $cap xvfb-run -a -s "-screen 0 1600x1200x24" flatpak run --socket=x11 \
        --env=QT_QPA_PLATFORM=xcb org.freecad.FreeCAD "$@"
fi
exec $cap flatpak run --command=FreeCADCmd org.freecad.FreeCAD "$@"
