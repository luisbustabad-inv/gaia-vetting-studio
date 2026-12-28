# `gaia-vetting-studio` (`v1.0.0`)

[![Live Demo — GitHub Pages](https://img.shields.io/badge/Live_Demo-GitHub_Pages-2ea44f?logo=github)](https://luisbustabad-inv.github.io/gaia-vetting-studio/)
[![Tests](https://github.com/luisbustabad-inv/gaia-vetting-studio/actions/workflows/tests.yml/badge.svg)](https://github.com/luisbustabad-inv/gaia-vetting-studio/actions/workflows/tests.yml)

**🌐 Live interactive app / App interactiva en vivo:** **https://luisbustabad-inv.github.io/gaia-vetting-studio/**

Interactive **23-trap light-curve simulator** and **100 % offline HTML5/Canvas forensic CSV explorer** for Gaia DR3/DR4, ZTF DR, and WISE/NEOWISE-R cross-survey catalogs.

- **Zero external CDNs & zero `fetch()` calls** — works both directly via `file://` ([`index.html`](index.html)) and deployed on GitHub Pages.
- **19-digit Gaia `source_id` safe** — strictly JS `string` (never `Number()`).
- **Trap #13 safe RFC-4180 CSV parser** — preserves `"NA"` Classical Nova types.
- **Deterministic PRNG (`Mulberry32`)** and paginated `50` rows/page table for 50,000+-row catalogs.

## Quick Start (Python CLI)

```bash
python -m gaia_vetting_studio list-traps
python -m gaia_vetting_studio simulate --scenario oid_offset --seed 42
python -m gaia_vetting_studio glare --mg0 -0.8 --bprp0 -0.15 --m1 4.0 --m2 3.0
python -m gaia_vetting_studio open
```

## Inicio rápido (ES)

Abre [`index.html`](index.html) directamente en cualquier navegador (sin Internet ni servidor) para simular las **23 trampas empíricas** (`Naive` frente a `gaia-vetting`), explorar el espectro de frecuencias con bandas lunares/diurnas sombreadas, medir el deslumbramiento a `585 nm / 860 nm`, o arrastrar cualquier CSV de `gaia-open-vetting-catalogs` para auditarlo en local de forma segura (IDs de 19 dígitos como texto y `"NA"` preservado).

## Companion Repositories

- [`luisbustabad-inv/gaia-open-vetting-catalogs`](https://github.com/luisbustabad-inv/gaia-open-vetting-catalogs) — Colors #1–#22 open-data Gaia DR3/DR4 vetting catalogs (all 22 published on Zenodo, `538` offline unit tests).
- [`luisbustabad-inv/gaia-vetting`](https://github.com/luisbustabad-inv/gaia-vetting) — Reusable offline Python library (`v1.1.0`) and `vetting-audit` CLI implementing all empirical anti-trap recipes.

## License

MIT — Bustabad Alonso, Luis (`ORCID: 0009-0007-7015-0353`).
