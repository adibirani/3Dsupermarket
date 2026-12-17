# CURRENT_STATUS.md

## Last updated
2026-12-17

## Current phase
Prototype implementation exists; requirements and scope alignment remain in progress.

## Version control
- Git repository initialized at the project root. Initial project commit contains the tracked source, assets, and project documentation; `node_modules/` and local `session1.json` are excluded.

## Active task
Resolve the documented scope discrepancy before the next feature task.

## Implemented and verified
- Local app server (`server.mjs`), responsive HTML/CSS interface (`index.html`, `style.css`, `shop.css`), Three.js scene (`app.js`), navigation/collision module (`navigation.js`), and product/cart panel (`shop.js`) are present.
- `package.json` declares Three.js `0.182.0`; scripts are `npm start` and `npm test`. `start.bat` can install Three.js if absent and launch the local server.
- Scene code generates 648 product instances and 216 shelf price labels across three double-sided shelf banks. Shelf labels show sample prices and 20% discounts.
- Keyboard/mouse/touch navigation, fixed eye height, collision checks, product inspection in a side panel, cart controls, and low/balanced render pixel-ratio settings are implemented in source.
- README documents local startup and controls. It reports the Intel graphics performance is not measured.
- `navigation.test.mjs` contains four Node test cases; tests were not run during this documentation reconciliation.

The repository includes a customer comments form and sample comments in `shop.js`, although comments are explicitly excluded from the approved current prototype scope in `PROJECT_CONTEXT.md` and the 2026-12-15 decision log. A cart is also implemented although cart integration was listed as future scope. These are code facts, not approved scope changes. No scope-removal or scope-change implementation was made during this reconciliation.

## Requirements not fully verified
- Desktop and mobile usability has not been manually checked in a browser during this reconciliation.
- Adaptive visual quality based on network speed and device performance is not implemented; the current selector only changes render pixel ratio.
- Camera pitch is clamped, but broader camera/movement acceptance limits remain unspecified.
- Extensible product attributes have not been verified as a formal data contract.

## Excluded from approved prototype scope (some code is present)
- Customer comments or customer-to-customer interaction.
- Customer choice between 2D and 3D shopping.
- Full shared shopping-cart integration between 2D and 3D modes.
- Additional environment types such as a library.

These are future roadmap items, not current prototype tasks.

## Known issues and blockers
- Product-comments implementation conflicts with approved prototype scope; user direction is needed on whether to remove/deactivate it or approve a scope change.
- A cart exists in code, while the shared 2D/3D cart is future roadmap. Its intended prototype status is not documented as an approved requirement.
- Camera movement limits are not specified.
- Adaptive quality thresholds and quality profiles are not specified.
- Performance acceptance criteria are not specified.
- Prototype completion criteria and current milestone are not specified.

## Next steps
1. Resolve the comments-versus-approved-scope discrepancy before further feature work.
2. Clarify whether the implemented standalone cart belongs in this prototype; do not treat it as the future shared cart without a decision.
3. Confirm whether the existing native JavaScript + Three.js implementation stack is acceptable as the chosen project stack.
4. Define measurable prototype acceptance criteria, including camera limits, mobile behavior, performance, and loading.
5. Run `npm test` and manually inspect the app in a WebGL-capable browser when implementation verification is requested.

## Run/build/test commands
Run: `npm start` (or `start.bat` on Windows). Test: `npm test` (`node --test navigation.test.mjs`). Tests not run during this reconciliation.
