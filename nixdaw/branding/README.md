# Your artwork

Files here replace the built-in artwork. The branding tool (`scripts/studio.sh`) puts them
here and names them in `profile.json`; you can also do that by hand.

| File | Used for | Best size |
|---|---|---|
| `logo.png` or `logo.svg` | boot menu, boot splash, Start button, About page | square, 512 x 512 |
| `wallpaper.png` or `wallpaper.jpg` | desktop background | 2560 x 1440 |
| `bootImage.png` or `bootImage.jpg` | background of the boot menu | 1920 x 1080, dark |

A flake only sees files that git tracks, so `git add branding` after copying one in by hand.
Use only pictures you have the right to use.
