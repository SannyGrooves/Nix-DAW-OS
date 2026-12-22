# iso-progress.sh SIZE_IN_MIB: turn the percentages from mksquashfs into readable lines.
total=${1:-0}
last=-1
gib() { printf '%d.%d' $(($1 / 1024)) $(($1 % 1024 * 10 / 1024)); }
span() { if [ "$1" -lt 60 ]; then echo "$1 s"; else echo "$((($1 + 30) / 60)) min"; fi; }
echo "Packing the system into the ISO: $(gib "$total") GiB. This is the longest step."
while IFS= read -r line; do
  if [[ ! $line =~ ^[0-9]+$ ]]; then
    [ -z "$line" ] || echo "$line"
    continue
  fi
  [ "$line" -gt "$last" ] || continue
  last=$line
  filled=$((line / 5))
  bar=$(printf '%*s' "$filled" '' | tr ' ' '#')$(printf '%*s' $((20 - filled)) '' | tr ' ' '-')
  left=
  # The first percents say little about the speed.
  if [ "$line" -ge 3 ] && [ "$line" -lt 100 ]; then
    left=", about $(span $((SECONDS * (100 - line) / line))) left"
  fi
  echo "Packing [$bar] $line%  $(gib $((total * line / 100))) of $(gib "$total") GiB, $(span $SECONDS) gone$left"
done
