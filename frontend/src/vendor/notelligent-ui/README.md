# Notelligent UI source

This directory contains the unmodified stylesheet, ECMAScript module and TypeScript declaration from [Notelligent UI 1.1.0](https://github.com/ymuichiro/notelligent-ui/tree/1.1.0/Web), commit `bc6574917ded762ba2972c5ffc0548f282183a02`.

Vite includes the stylesheet and the used module functions in the application build. The declaration is available at build time. No runtime request to the upstream repository is required. The rest of the application defines its own theme and profile layout.

To verify the retained sources, run `shasum -a 256 -c SHA256SUMS` on macOS or `sha256sum -c SHA256SUMS` on Linux from this directory. To update the UI sources, check out the intended upstream tag, compare the commit, replace the files without editing them, update this version reference and the checksum, and rerun the application checks.

The upstream sources are identified separately from the application source. This copy does not assign an additional license to them.
