#!/usr/bin/env bash
# Review exports are available even on violations. Fabrication requires clean checks.
set -euo pipefail
cd "$(dirname "$0")/.."
OUT=outputs
REPORT=$OUT/reports
MODE=review
SAVE=0
for arg in "$@"; do
    case "$arg" in
        review|fabrication) MODE=$arg ;;
        --save) SAVE=1 ;;
        *) echo 'Usage: scripts/export_all.sh [review|fabrication] [--save]' >&2; exit 2 ;;
    esac
done
TMP=$(mktemp -d /tmp/ailink-export.XXXXXX)
trap 'rm -rf "$TMP"' EXIT
WORK=hardware
if (( ! SAVE )); then
    WORK=$TMP/hardware
    cp -a hardware "$WORK"
fi
SCH=$WORK/ailink.kicad_sch
PCB=$WORK/ailink.kicad_pcb
export AILINK_HW="$WORK" AILINK_PCB="$PCB"
mkdir -p "$REPORT"
# Withdraw previous releases and retire only known, script-generated legacy files.
rm -f "$OUT"/{ailink-fab.zip,ailink-gerbers.zip,FAB-NOTES.md,ailink.net,verification.json} \
    "$OUT"/ailink-{bom,positions}-{FS,HS}.csv "$OUT"/ailink-schematic-{FS,HS}.pdf \
    "$OUT"/ailink-schematic-[0-9]*.png "$OUT"/{drc-report.json,drc-report.txt,erc-report.txt,si-report.txt} \
    "$OUT"/{netlist,product,assembly}-check.txt "$REPORT/verification.json"
rm -rf "$OUT/gerbers" "$OUT/assembly"
status=0
python3 scripts/verify_netlist.py > "$REPORT/netlist-check.txt" || status=1
kicad-cli sch erc --severity-all --exit-code-violations --format report \
    -o "$REPORT/erc-report.txt" "$SCH" || status=1
python3 scripts/pcb_drc.py --refill-zones --save-board --exit-code-violations \
    --format json -o "$REPORT/drc-report.json" "$PCB" || status=1
python3 scripts/si_check.py "$PCB" > "$REPORT/si-report.txt" || status=1
python3 scripts/check_product.py > "$REPORT/product-check.txt" || status=1

# No variant overrides: the schematic, native placement origins and paste match.
kicad-cli sch export pdf --theme ailink-st-mb1137 --default-font 'Times New Roman' \
    -o "$OUT/ailink-schematic.pdf" "$SCH"
kicad-cli sch export bom --exclude-dnp --fields 'Reference,Value,Footprint,MPN,Spec' \
    --labels 'Ref,Value,Footprint,MPN,Spec' -o "$OUT/ailink-bom.csv" "$SCH"
kicad-cli pcb export pos --format csv --units mm --side both --exclude-dnp --use-drill-file-origin \
    -o "$OUT/ailink-positions.csv" "$PCB"
python3 scripts/check_assembly.py "$OUT" "$PCB" > "$REPORT/assembly-check.txt" 2>&1 || status=1
python3 scripts/render_layout.py
python3 - "$status" "$REPORT/verification.json" <<'PY'
import hashlib,json,pathlib,sys
sys.path.insert(0,'scripts')
from product_config import REVISION
files=['hardware/ailink.kicad_sch','hardware/ailink-architecture.kicad_sch',
       'hardware/lib/ailink.kicad_sym',
       'hardware/lib/ST_Nucleo.kicad_sym','hardware/sym-lib-table',
       'hardware/ailink.kicad_pcb','hardware/ailink.kicad_pro','hardware/ailink.kicad_dru','hardware/ailink-schematic.kicad_wks',
       'hardware/fp-lib-table']
files.extend(str(p) for p in sorted(pathlib.Path('hardware/lib').glob('*/*')) if p.is_file())
pathlib.Path(sys.argv[2]).write_text(json.dumps({
    'revision':REVISION, 'digital_checks_passed':sys.argv[1]=='0',
    'production_qualified':False,
    'sha256':{p:hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest() for p in files}
},indent=2)+'\n')
PY
if (( status != 0 )); then
    echo "Review exports written; digital checks failed (see $REPORT/). Fabrication outputs withheld." >&2
    exit 1
fi
if [[ "$MODE" == fabrication ]]; then
    FAB=$TMP/fab
    mkdir -p "$FAB/gerbers" "$FAB/assembly"
    kicad-cli pcb export gerbers --use-drill-file-origin --check-zones \
        --layers 'F.Cu,In1.Cu,In2.Cu,B.Cu,F.Mask,B.Mask,F.Paste,B.Paste,F.SilkS,B.SilkS,Edge.Cuts' \
        -o "$FAB/gerbers/" "$PCB"
    kicad-cli pcb export drill --drill-origin plot --excellon-separate-th \
        --generate-map --map-format pdf --generate-report \
        --report-path "$FAB/gerbers/ailink-drill-report.txt" -o "$FAB/gerbers/" "$PCB"
    cp "$OUT"/ailink-{bom,positions}.csv "$FAB/assembly/"
    cp docs/design/fab-notes.md "$FAB/FAB-NOTES.md"
    cp "$REPORT/verification.json" "$FAB/"
    (cd "$FAB" && zip -qr ../ailink-fab.zip gerbers assembly FAB-NOTES.md verification.json)
    mv "$TMP/ailink-fab.zip" "$OUT/"
fi
echo "Current review exports written to $OUT/; see docs/design/fab-notes.md for physical qualification."
