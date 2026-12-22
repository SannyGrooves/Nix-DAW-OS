#!/usr/bin/env bash
# Behind the "Latency Checker" menu entry: measure, make the report and open it.
#   nixdaw-latency-report [seconds]
# Only the measurement runs as root; the report files are written by you.
set -u
checker='@checker@'
seconds=${1:-30}
folder=$HOME/latency-reports
mkdir -p "$folder"
report=$folder/$(date +%Y-%m-%d_%H%M%S)

echo "DPC and audio latency check"
echo "Start your project and let it play. Measuring takes about $((2 * seconds)) seconds."
echo
if sudo "$checker" --seconds "$seconds" --json - >"$report.json" &&
  "$checker" --render "$report.json" --html "$report.html"; then
  echo "Report: $report.html"
  xdg-open "$report.html"
else
  echo "The check did not finish."
fi
read -r -p "Press Enter to close. "
