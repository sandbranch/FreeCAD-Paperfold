#!/bin/sh
# Update the workbench's Qt translation files and compile them.
#
#   tools/update_translations.sh            lupdate (all .ts) + lrelease (all .qm)
#   tools/update_translations.sh release    lrelease only
#
# Uses Qt 6 lupdate/lrelease from PATH, else from the org.kde.Sdk flatpak
# (flatpak install flathub org.kde.Sdk//6.11). Regenerate the schema texts
# first: python3 tools/gen_schema_strings.py and tools/gen_core_strings.py
set -e
root=$(cd "$(dirname "$0")/.." && pwd)
tr="$root/freecad/paperfold/resources/translations"
sdk=${PAPERFOLD_QT_SDK:-org.kde.Sdk//6.11}

qt() {  # qt TOOL ARGS...
    if command -v "$1" >/dev/null 2>&1; then
        "$@"
    else
        tool=$1; shift
        flatpak run --filesystem="$root" --command="$tool" "$sdk" "$@"
    fi
}

if [ "$1" != "release" ]; then
    # template plus every locale; -no-obsolete drops texts no longer in the code
    for ts in "$tr"/PaperFold.ts "$tr"/PaperFold_*.ts; do
        [ -e "$ts" ] || continue
        qt lupdate -extensions py -no-obsolete -locations relative "$root/freecad/paperfold" -ts "$ts"
    done
    # property editor texts derived from the schema texts
    python3 "$root/tools/fill_property_texts.py"
fi
for ts in "$tr"/PaperFold_*.ts; do
    [ -e "$ts" ] || continue
    qt lrelease "$ts" -qm "${ts%.ts}.qm"
done
