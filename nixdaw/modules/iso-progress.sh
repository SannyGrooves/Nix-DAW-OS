# iso-progress.sh SIZE_IN_MIB: turn the percentages from mksquashfs into readable lines.
total=${1:-0}
last=-1
gib() { printf '%d.%d' $(($1 / 1024)) $(($1 % 1024 * 10 / 1024)); }
span() { if [ "$1" -lt 60 ]; then echo "$1 s"; else echo "$((($1 + 30) / 60)) min"; fi; }
echo "Packing the system into the ISO: $(gib "$total") GiB. This is the longest step."
show() {
  filled=$((last / 5))
  bar=$(printf '%*s' "$filled" '' | tr ' ' '#')$(printf '%*s' $((20 - filled)) '' | tr ' ' '-')
  left=
  # The first percents say little about the speed.
  if [ "$last" -ge 5 ] && [ "$last" -lt 100 ]; then
    left=", about $(span $((SECONDS * (100 - last) / last))) left"
  fi
  echo "Packing [$bar] $last%  $(gib $((total * last / 100))) of $(gib "$total") GiB, $(span $SECONDS) gone$left"
}
while true; do
  # One percent can take minutes. Say every 15 seconds that the work goes on.
  if IFS= read -r -t "${HEARTBEAT:-15}" line; then
    if [[ ! $line =~ ^[0-9]+$ ]]; then
      [ -z "$line" ] || echo "$line"
    elif [ "$line" -gt "$last" ]; then
      last=$line
      show
    fi
  elif [ $? -gt 128 ]; then
    [ "$last" -lt 0 ] || [ "$last" -eq 100 ] || show
  else
    break
  fi
done
