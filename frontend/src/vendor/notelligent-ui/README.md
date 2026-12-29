# Notelligent UI source

This directory contains the unmodified stylesheet from [Notelligent UI 1.0.0](https://github.com/ymuichiro/notelligent-ui/tree/1.0.0/Web), commit `a35d4673d877dbb071a5ac4aeb6deaddf57a62db`.

Vite includes the stylesheet in the application build. No runtime request to the upstream repository is required. The rest of the application defines its own theme and profile layout.

To verify the retained source, run `shasum -a 256 -c SHA256SUMS` on macOS or `sha256sum -c SHA256SUMS` on Linux from this directory. To update the stylesheet, check out the intended upstream tag, compare the commit, replace the file without editing it, update this version reference and the checksum, and rerun the application checks.

The upstream stylesheet is identified separately from the application source. This copy does not assign an additional license to it.
