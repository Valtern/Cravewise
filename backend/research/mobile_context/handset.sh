#!/system/bin/sh
# Run in the isolated ADB research directory. APK measurements use the unmodified Android APIs.
set -eu
stage="${1:?rank or verify}"
input="${2:-$stage}"
case "$stage" in rank|verify) ;; *) exit 2 ;; esac
case "$input" in *[!a-zA-Z0-9_-]*|"") exit 2 ;; esac
cd /data/local/tmp/cw-context-20261201
export LD_LIBRARY_PATH=.
case "$input" in *-parity|*-fresh) export CW_CONTEXT_TRACE=1 ;; esac
data=/sdcard/Android/data/dev.cravewise.mobilebench/files
./libcwcontext.so "$data/$stage.gguf" "$stage" < "$input.tsv" > "$input.jsonl" 2> "$input.log" &
engine=$!
trap 'kill "$engine" 2>/dev/null || true' EXIT INT TERM
start=$(date +%s)
printf '%s\n' 'elapsed_s temp_deci_c thermal_status rss_kib pss_kib' > "$input-sensors.tsv"
while kill -0 "$engine" 2>/dev/null; do
    elapsed=$(($(date +%s) - start))
    temp=$(dumpsys battery | awk '$1=="temperature:" {print $2;exit}')
    severity=$(dumpsys thermalservice | awk '/Thermal Status:/ {print $NF;exit}')
    rss=$(awk '/VmRSS:/ {print $2}' "/proc/$engine/status" 2>/dev/null || true)
    pss=$(awk '$1=="Pss:" {print $2}' "/proc/$engine/smaps_rollup" 2>/dev/null || true)
    printf '%s %s %s %s %s\n' "$elapsed" "${temp:--1}" "${severity:--1}" "${rss:--1}" "${pss:--1}" >> "$input-sensors.tsv"
    if [ "${temp:-0}" -ge 430 ] || [ "${severity:-0}" -ge 3 ] || [ "$elapsed" -ge 3600 ]; then
        echo "Stopped at thermal or duration cutoff" >&2
        exit 3
    fi
    sleep 6
done
wait "$engine"
trap - EXIT INT TERM
wc -l "$input.jsonl"
