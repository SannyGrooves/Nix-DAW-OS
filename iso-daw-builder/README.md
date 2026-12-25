# ISO DAW Builder, ready to install

[Download iso-daw-builder.zip](https://github.com/SannyGrooves/Nix-DAW-OS/raw/main/iso-daw-builder/iso-daw-builder.zip)

**Windows 11:** extract all of it and double-click **Install ISO DAW Builder.cmd**. Choose **1** to install or repair, **2** to update, **3** to delete temporary files.

**Linux:**

```bash
sudo apt install -y unzip && unzip iso-daw-builder.zip
iso-daw-builder/source/installer/linux/install.sh
~/.local/bin/iso-daw-builder --open
```

The [installation guide](../nixdaw/docs/01-setup-windows11.md) has every step. `iso-daw-builder.zip.sha256` holds the checksum.

The zip is made from [`nixdaw/`](../nixdaw/). After a change there, renew it with `nixdaw/scripts/package-builder.sh --publish` and commit the result.
