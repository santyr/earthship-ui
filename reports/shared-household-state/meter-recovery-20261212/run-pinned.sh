#!/bin/bash
set -euo pipefail
umask 077
folder=$(cd "$(dirname "$0")" && pwd -P)
md=$(dirname "$folder")
w=$(dirname "$md")
t=$w/thermal
new=$w/pv-incremental-20261212
owner=$HOME/.local/state/household-intel/calibrated-energy
py=$HOME/earthship-ui/artifacts/weathernext3-capabilities.local/supported-environment-20261023T060710631462Z/bin/python3.12
cd "$md"
case "$1" in
check) mounts=() ;;
install|return)
    mounts=(--bind "$owner/outcomes" "$owner/outcomes" --bind "$owner/worker.lock" "$owner/worker.lock")
    ;;
*) exit 2 ;;
esac
extra=()
if test "$1" = return; then
    test "$#" = 5
    extra=(--installed "$5")
else
    test "$#" = 4
fi
test "$(realpath "$2")" = "$2"
test "$(dirname "$2")" = "$folder"
test -e "$2/result.private.json"
test "$(jq -r '.restored_exactly and (.production_writes == false)' "$2/result.private.json")" = true
export PYTHONPATH="$md/scorer/openhab/scripts:$md/packed-audit:$HOME/Solar_PV/analytics/src"
export TMPDIR="$md/scratch" EARTHSHIP_CALIBRATED_ARCHIVE_POLICY=expanded-8g-32k-forecast20k-20261114-v1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
idle() {
    bash "$md/preflight.sh" "$t" "$new"
    test "$(systemctl --user show household-calibrated-score.service -p WorkingDirectory --value)" = "$md/scorer"
    test "$(systemctl --user show household-calibrated-score.service -p Result --value)" = success
    test -z "$(systemctl --user list-jobs --no-legend |grep -E 'household-|thermal-|daily-pv|weathernext' || true)" || exit 75
    pool=/sys/fs/cgroup/user.slice/user-$(id -u).slice/user@$(id -u).service/earthship.slice/earthship-work.slice
    test -d "$pool" && ! compgen -G "$pool/earthship-job-*.scope" >/dev/null || exit 75
}
idle
/usr/bin/python3 -I -B select-reader.py rollback
exec 9<selection.lock
flock -n 9 || exit 75
idle
evidence=$(mktemp -d "$folder/operation-XXXXXXXX")
echo "${evidence##*/}"
/usr/bin/python3 -I -B "$t/source/scripts/run-household-job.py" --production --minimum-mib 768 --preferred-mib 768 --tasks 24 --seconds 15 -- \
    /usr/bin/bwrap --ro-bind / / --bind "$evidence" "$evidence" --bind "$TMPDIR" "$TMPDIR" "${mounts[@]}" \
    --proc /proc --dev /dev --unshare-net "$py" -B meter-recovery/pinned_batch.py "${@:1:4}" "$evidence" "${extra[@]}"
