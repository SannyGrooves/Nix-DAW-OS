# Run the real Impossible OS in a virtual machine: its kernel cannot run on top of Linux.
{ writeShellApplication, qemu_kvm, OVMF }:
writeShellApplication {
  name = "impossible-vm";
  runtimeInputs = [ qemu_kvm ];
  text = ''
    if [ $# -lt 1 ] || [ ! -f "$1" ]; then
      echo "usage: impossible-vm path/to/impossible-os.iso [extra qemu options]" >&2
      exit 2
    fi
    image=$1
    shift
    vars=$(mktemp)
    trap 'rm -f "$vars"' EXIT
    cp --no-preserve=mode ${OVMF.fd}/FV/OVMF_VARS.fd "$vars"
    accel=tcg
    cpu=max
    if [ -w /dev/kvm ]; then
      accel=kvm
      cpu=host
    fi
    # The image is both a disc and a disk. Attached as a disk it can also save files.
    qemu-system-x86_64 -machine q35 -accel "$accel" -cpu "$cpu" -m 2048 \
      -drive if=pflash,format=raw,readonly=on,file=${OVMF.fd}/FV/OVMF_CODE.fd \
      -drive if=pflash,format=raw,file="$vars" \
      -drive file="$image",format=raw,snapshot=on \
      -serial stdio "$@"
  '';
}
