# `gaia-vetting-studio` (`v1.2.0`)

[![Live Demo — GitHub Pages](https://img.shields.io/badge/Live_Demo-GitHub_Pages-2ea44f?logo=github)](https://luisbustabad-inv.github.io/gaia-vetting-studio/)
[![Tests](https://github.com/luisbustabad-inv/gaia-vetting-studio/actions/workflows/tests.yml/badge.svg)](https://github.com/luisbustabad-inv/gaia-vetting-studio/actions/workflows/tests.yml)

**🌐 Live interactive app / App interactiva en vivo:** **https://luisbustabad-inv.github.io/gaia-vetting-studio/**

Interactive **7-scenario light-curve simulator and 25-trap atlas** and **100 % offline HTML5/Canvas forensic CSV explorer** for Gaia DR3/DR4, ZTF DR, and WISE/NEOWISE-R cross-survey catalogs.

- **Zero external CDNs & zero `fetch()` calls** — works both directly via `file://` ([`index.html`](index.html)) and on static hosting once configured.
- **19-digit Gaia `source_id` & secondary `*_sid` safe** — strictly JS `string` (never `Number()`) and flags malformed secondary `*_sid` cells (e.g. `matched_dr3_sid` scientific notation).
- **Trap #13 safe UTF-8 CSV reader** — preserves `"NA"` Classical Nova types.
- **Deterministic PRNG (`Mulberry32`)** and paginated `50` rows/page table for 50,000+-row catalogs.

### Local review build

Both simulations assume a known scenario. Python checks candidates at supplied parameters.
The web periodogram fits sinusoids to the aligned synthetic points. It does not
perform a BLS search or permutations. The two generators use different cadences
and random number generators. CSV checks are limited to named columns and do
not validate scientific classifications. A warning about zero p/FAP calls for review.
The atlas entry #23 applies the C023 cut m2_lower ≥ 1.2 solar masses in gaiadr4.nss_masses.

The Python demonstration now reports INJECTED_CANDIDATE_PASSES_BLS_CHECKS for
a candidate that passes its supplied checks. The injected period of a clean EB
defaults to 0.6137 d and an explicitly supplied value takes precedence.
Install the companion gaia-vetting library first, then run `python -m pip install .`.

## Quick Start (Python CLI)

```bash
python -m gaia_vetting_studio list-traps
python -m gaia_vetting_studio simulate --scenario oid_offset --seed 42
python -m gaia_vetting_studio glare --mg0 -0.8 --bprp0 -0.15 --m1 4.0 --m2 3.0
python -m gaia_vetting_studio open
```

## Inicio rápido (ES)

Abre [`index.html`](index.html) directamente en cualquier navegador (sin Internet ni servidor) para consultar **25 fichas** y simular **7 escenarios**, explorar el periodograma de Lomb–Scargle ponderado con bandas lunares y diurnas, medir el deslumbramiento a `585 nm / 860 nm`, o arrastrar cualquier CSV de `gaia-open-vetting-catalogs` para auditarlo en local de forma segura (IDs de 19 dígitos como texto, columnas `*_sid` comprobadas y `"NA"` preservado).

## Companion Repositories

- [`luisbustabad-inv/gaia-open-vetting-catalogs`](https://github.com/luisbustabad-inv/gaia-open-vetting-catalogs) — Colors #1–#25 externally audited (plus ongoing series). See `catalogs_index.json` for release status per color.
- [`luisbustabad-inv/gaia-vetting`](https://github.com/luisbustabad-inv/gaia-vetting) — Reusable offline Python library (`v1.2.0`) and `vetting-audit` CLI implementing all 25 empirical anti-trap recipes.

## License

MIT — Bustabad Alonso, Luis (`ORCID: 0009-0007-7015-0353`).
