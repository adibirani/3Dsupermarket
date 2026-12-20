# CURRENT_STATUS.md

## 2026-12-19 — Category selection and shelf preview

Added predefined categories, category-based placement suggestions and a centered 3×3 shelf preview to the management page. Existing managed products can be relocated with stock and reservations. Preview is reconstructed from placement records and does not change data until confirmation.

## 2026-12-19 — Shelf placement planning

Added category-based shelf suggestions and explicit assignment in the management page. Assigned products share one stock position across batches. The storefront renders assigned product names. The planner uses unstocked demo groups and preserves stocked positions. 54 backend and five frontend tests passed.

## 2026-12-19 — Text shelf life

The management form accepts free-text shelf life and weight. An additive migration backs up SQLite and copies existing month values into shelf-life labels. The backend derives months from simple month labels for expiry calculation. 53 backend tests passed.

## 2026-12-18 — Cart reservation expiry

Added a 15-minute cart activity deadline, a 30-second visible-page heartbeat, and a 60-second backend cleanup sweep. Expired carts retain their requested items until return, when available quantities are re-reserved and adjusted. The additive SQLite migration verifies a backup before changing the cart table. Backend is running on port 8001. 52 backend tests and five frontend tests passed.

## 2026-12-18 — Crouching and readability

Added a crouch toggle on C and the store controls. Increased CSS text sizes by 10 px in the storefront and management page. Scene texture artwork is unchanged. Five frontend tests passed.

## 2026-12-18 — Cart stock reservations

Cart changes reserve and release registered placement stock, reject insufficient quantities and update 3D visibility. Reservations persist until items are removed; abandoned carts have no automatic expiry yet. 43 backend tests passed with isolated SQLite.

## 2026-12-18 — Backend port

The previous process on port 8000 returned 404 for the stock summary. The current backend was started on port 8001 and the frontend default and batch launcher were updated. The stock summary returned HTTP 200 with an empty object, indicating no registered stock records.

## 2026-12-18 — Catalog stock and locations

Added a stock summary endpoint and catalog stock totals. The management page shows grouped shelf locations and individual placement coordinates. Unregistered stock is distinguished from zero. All 42 backend and 5 frontend tests passed.

## 2026-12-18 — Persian yeh normalization

The management page and product/batch input schemas normalize ي to ی. All 41 backend tests passed using isolated SQLite.

## 2026-12-18 — Product management panel

Added a standalone Persian management page for product search, creation and editing, and batch listing and registration. The existing product PATCH endpoint now accepts the editable product fields. All 40 backend tests passed with in-memory SQLite. Browser product creation, editing, Persian barcode search and batch registration were verified against an independent temporary SQLite database. The page is available at `/admin.html`.

## Legacy calendar conversion

An explicit copy-only conversion command is available in `app.convert_legacy_calendar`. It validates a backup, converts stored Gregorian dates to equivalent Jalali dates, preserves nulls and records completion transactionally. The project database was inspected read-only for storage types and was not migrated. See README for the copy command.

## Retail date plausibility

The first batch automatically sets the product calendar from its production year. Jalali years 1300–1600 and Gregorian years 1900–2200 are accepted when valid. Later batches must match. No dates are automatically converted for storage.

## 2026-12-18 — Product date_calendar

Replaced custom Jalali leap calculation with jdatetime 6.1.1. New products default to JALALI. The additive SQLite migration backs up the database and preserves existing dates, assigning GREGORIAN unless explicit legacy Jalali metadata and date values support JALALI. Calendar changes are rejected for products with batches. Tests use isolated SQLite.

## 2026-12-18 — Product calendars

Added JALALI and GREGORIAN product calendars. Batch dates are stored as calendar-specific strings. Existing products default to GREGORIAN through an additive SQLite migration with backup. FEFO compares dates in memory. Restart the backend to apply the migration.

## 2026-12-18 — Placement stock and expiry ordering

Added placement stock registration and a product stock plan ordered by expiry. Product details show the first eligible batch. Existing stock quantities were not inferred. Restart the backend and register stock through the API. Checkout and stock deduction remain outside the prototype.

## 2026-12-18 — Persian prices and labels

Converted the ۳۶ existing demo products to IRR at ۱ USD = ۱٬۰۰۰٬۰۰۰ IRR after creating a SQLite backup. API IRR amounts represent whole rials. Store signs, package labels, product names and price formatting use Persian. Restart the backend for the new defaults and API behavior.

## 2026-12-18 — Product batches

Added optional unique barcodes, positive shelf life and persisted product batches. Batch expiry is supplied from packaging or calculated in calendar months at creation. Unknown expiry remains null. Existing SQLite databases receive an additive migration with a timestamped backup. Restart the backend to load changes. Product prices drive the derived discount and shelf labels use the product associated with each label group.

Backend and frontend automated tests passed on 2026-12-18. Browser rendering after the label change remains unverified.

## Last updated
2026-12-17

## Current phase
Backend integration complete; visual refinement implemented, target-hardware performance measurement pending.

## Version control
- Git repository initialized at the project root. Initial project commit contains the tracked source, assets, and project documentation; `node_modules/` and local `session1.json` are excluded.

## Active task
Measure performance of the visual refinement on representative modest integrated graphics.

## Implemented and verified
- Local app server (`server.mjs`), responsive HTML/CSS interface (`index.html`, `style.css`, `shop.css`), Three.js scene (`app.js`), navigation/collision module (`navigation.js`), and product/cart panel (`shop.js`) are present.
- `package.json` declares Three.js `0.182.0`; scripts are `npm start` and `npm test`. `start.bat` can install Three.js if absent and launch the local server.
- Scene code generates 648 product instances and 216 shelf price labels across three double-sided shelf banks. Shelf labels show sample prices and 20% discounts.
- Keyboard/mouse/touch navigation, fixed eye height, collision checks, product inspection in a side panel, cart controls, and low/balanced render pixel-ratio settings are implemented in source.
- Store floor and package labels use procedural Canvas textures with category illustrations; box-shaped products have rounded corners, bottles have smoother profiles, and products have soft baked contact shading. Resolution behavior remains the existing capped balanced/low setting; no adaptive resolution changes are applied.
- Both the welcome preview and tour start now face down an aisle; the entrance reset still returns to the front door.
- README documents local startup and controls. It reports the Intel graphics performance is not measured.
- `navigation.test.mjs` contains four Node test cases.

Backend integration added:
- FastAPI + SQLAlchemy 2.x + SQLite under `backend/`; seed creates 36 stable demo Product records, 648 stable Placement records, and idempotent demo comments. Price labels group each 3 facing placements (216 groups).
- `start-backend.bat` lets Windows users launch the backend by double-clicking from the project root; it prepares the virtual environment/dependencies and seeds a missing database.
- Versioned API provides health, products, placements, comments, and persistent guest cart endpoints. Prices and cart totals use integer minor units.
- Frontend loads API catalog/placements/cart before constructing the Three.js experience. Raycaster instance IDs map to stable placement IDs then product IDs. Comments and cart operations use `api.js`; cart ID alone is stored in localStorage.
- SQLite path is `backend/data/store.db`; `.gitignore` excludes it and the Python virtual environment. `Base.metadata.create_all` initializes missing tables without dropping tables; seed is an explicit repeatable command.
- Backend test suite: 5 tests passed, including file-backed database close/reopen persistence, using temporary test databases. `npm.cmd test`: 4 tests passed. Live GET smoke check returned health ok, 36 products, 648 placements, frontend 200, and API module 200.

The user-approved backend request supersedes the earlier exclusion of product comments and now includes persistent product comments and a persistent guest cart. Customer-to-customer chat, authentication, checkout, and the future shared 2D/3D cart remain out of scope.

## Requirements not fully verified
- Desktop and mobile usability has not been manually checked in a browser during this reconciliation.
- Appearance remains stylized and does not yet match the supplied reference's photographic level of realism.
- Camera pitch is clamped, but broader camera/movement acceptance limits remain unspecified.
- Extensible product attributes have not been verified as a formal data contract.

## Excluded from approved prototype scope
- Customer-to-customer chat or live shopping.
- Customer choice between 2D and 3D shopping.
- Full shared shopping-cart integration between 2D and 3D modes.
- Additional environment types such as a library.

These are future roadmap items, not current prototype tasks.

## Known issues and blockers
- Visual preview confirmed the aisle view and products render without browser console errors. Smooth performance has not been measured on the specified 8 GB Intel integrated-graphics hardware.
- The scene is more detailed but remains a lightweight stylized scene, not photorealistic product/lighting assets.
- Browser end-to-end test is not automated.
- `create_all` initializes a new schema but is not a schema migration tool; no Alembic migrations are configured. Back up the SQLite DB before future schema alterations.
- Shelf scene geometry remains generated by existing frontend code; backend placement data is the stable authority matched by deterministic coordinates/visual attributes. If layout formulas change, update the seed and frontend mapping together.
- Camera movement limits are not specified.
- Runtime network-based quality adaptation is not implemented; the existing quality selector remains manual.
- Performance acceptance criteria are not specified.
- Prototype completion criteria and current milestone are not specified.

## Next steps
1. Measure FPS and memory on a representative 8 GB integrated-graphics computer after the visual-detail changes.
2. Check product/shelf readability and startup on desktop and mobile browsers.
3. Add a formal migration tool before future database schema changes.
4. Define measurable completion criteria for camera, compatibility, performance, and loading.

## Run/build/test commands
Backend: double-click `start-backend.bat`, or run `.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000` from `backend`. Frontend from root: `npm.cmd start`. Backend tests from `backend`: `.\.venv\Scripts\python.exe -m pytest -q`. Frontend tests from root: `npm.cmd test`.
