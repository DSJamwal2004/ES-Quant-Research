# Self-hosted fonts

These variable font files are vendored directly into the repo and loaded via
`next/font/local` instead of `next/font/google`, so the production build has
no external network dependency on fonts.googleapis.com.

| File | Family | Source | License |
|---|---|---|---|
| `Fraunces-Variable.woff2` | Fraunces (roman) | github.com/undercasetype/Fraunces | OFL 1.1 (`licenses/Fraunces-OFL.txt`) |
| `Fraunces-Italic-Variable.woff2` | Fraunces (italic) | github.com/undercasetype/Fraunces | OFL 1.1 |
| `Archivo-Variable.woff2` | Archivo | github.com/Omnibus-Type/Archivo | OFL 1.1 (`licenses/Archivo-OFL.txt`) |
| `JetBrainsMono-Variable.woff2` | JetBrains Mono | github.com/JetBrains/JetBrainsMono | OFL 1.1 (`licenses/JetBrainsMono-OFL.txt`) |

All three are variable fonts (single file covers the whole weight range used
on the site); Archivo's variable TTF was converted to woff2 with `fonttools`
for transfer size, all other files are the upstream project's own webfont
builds, unmodified.
