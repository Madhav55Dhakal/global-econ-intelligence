# Buyer Handoff & Data Rights Summary
- Code & automation: MIT License (`LICENSE`).
- World Bank WDI: CC BY 4.0 (attribution required; no endorsement implied).
- FRED: Verify per-series copyright and redistribution terms before commercial resale.
- Markets & conflict feeds: Cached/delayed snapshots unless wired to a buyer-licensed API via `worker/edge_proxy.js` and `config/providers.json`.
- Cadence: Scheduled GitHub Actions for validated snapshots + visibility-aware `api/state.json` polling (`GEI_AUTO_REFRESH_V1`).
