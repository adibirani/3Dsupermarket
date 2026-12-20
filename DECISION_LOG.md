# DECISION_LOG.md

## 2026-12-19 — Operator placement review

- Status `approved`
- The operator selects a category and confirms a suggested shelf position after viewing its surrounding placements. Existing managed positions may be moved with their stock and reservations in one transaction.

## 2026-12-19 — Product shelf assignment

- Status `approved`
- Suggest unstocked demo shelf groups by category, favor vertical and adjacent positions on the same shelf side. Require an explicit assignment and use one central stock position for all batches of the product.

## 2026-12-19 — Text product attributes

- Status `approved`
- Store shelf-life labels as text and retain the numeric month field for automatic expiry calculation and existing API clients. Weight or volume remains free text.

## 2026-12-18 — Cart activity deadline

- Status `approved`
- Expire stock reservations 15 minutes after the last valid activity. Use visible-page heartbeats every 30 seconds and periodic backend cleanup. On return, reallocate available stock and adjust the cart if needed.

## 2026-12-18 — Cart and shelf stock

- Status `approved`
- Reserve registered stock when added to a cart and release it on quantity reduction or removal. Hide exhausted placements in the store. Products without stock records retain legacy behavior.

## 2026-12-18 — Persian operator input

- Status `approved`
- Normalize Arabic ي to Persian ی on management input and in product and batch API schemas. Existing database records are not migrated.

## 2026-12-18 — Product management page

- Status `approved`
- Use a separate native HTML/CSS/JavaScript page with the existing product and batch API routes. Generate missing product IDs and SKUs in the backend.
- The existing first-batch calendar detection and calendar lock remain in effect. The page does not create 3D placements.

## Legacy dates converted to Jalali

- Status `approved`
- Convert existing batch dates to equivalent Jalali dates and set existing products to JALALI in an explicit, backed-up SQLite transaction. Record completion to prevent repeat conversion. New batch detection remains unchanged.

## Retail date plausibility

- Status `approved`
- Detect the calendar from the first batch's production year. Subsequent batches must match the product calendar. Use distinct supported year ranges for modern retail dates.

## 2026-12-18 — Product date_calendar and library

- Status `approved`
- Supersedes the calendar field name and custom calculation from the preceding calendar decision. Use `date_calendar`, default JALALI for new products and jdatetime for Jalali validation and leap years. Preserve existing dates during migration.

## 2026-12-18 — Calendar per product

- Status `approved`
- Store each batch date once in the product calendar. Calculate shelf life using that calendar and compare dates transiently for stock selection. Preserve existing Gregorian dates.

## 2026-12-18 — Batch stock by placement

- Status `approved`
- Link batches and placements through quantities and suggest the earliest valid expiry first. Preserve product identity in the cart and comments. Exclude unknown and expired dates from automatic suggestions.

## 2026-12-18 — Persian storefront and IRR

- Status `approved`
- Use Persian labels and IRR prices. Convert existing demo USD prices at the user supplied rate of ۱٬۰۰۰٬۰۰۰ IRR per USD. Store IRR amounts as whole rials.

## 2026-12-18 — Product batches

- Status `approved`
- Store expiry on each batch, using the supplied packaging date or calculating from the product shelf life at creation. Existing batch dates remain unchanged when shelf life changes.
- Preserve existing API fields and use an additive SQLite migration with a backup.

Record decisions chronologically. Status values: `approved`, `proposed`, `superseded`, `rejected`.

## 2026-12-15 — Initial product scope

- Status: `approved`
- Decision: The initial deliverable is a prototype focused on the 3D environment.
- Context: The broader platform may later support additional spaces and commerce capabilities.
- Consequence: Keep the current prototype focused; do not silently add later-phase features.

## 2026-12-15 — Target platforms

- Status: `approved`
- Decision: Desktop and mobile are target platforms.
- Context: The virtual store should be accessible from both classes of devices.
- Consequence: Consider responsive rendering and input/navigation design from the beginning. Exact browser/device support remains TBD.

## 2026-12-15 — Performance and hardware constraint

- Status: `approved`
- Decision: The experience must remain lightweight and run smoothly on a computer with 8 GB RAM and ordinary Intel graphics described as approximately 2 GB.
- Context: The project should not require high-end gaming hardware.
- Consequence: Performance and asset budgets are architectural concerns, not late-stage polish.

## 2026-12-15 — Adaptive visual quality

- Status: `approved` (requirement); implementation details `TBD`
- Decision: Visual quality may be adjusted according to internet speed and the customer's computer performance/loading capability.
- Context: The experience must balance visual fidelity, loading time, and runtime performance.
- Consequence: Design quality levels and runtime adaptation. Exact metrics, thresholds, and tiers remain undecided.

## 2026-12-15 — Product information placement

- Status: `approved`
- Decision: Product details should appear in a side menu/panel, not as text overlaid directly on 3D objects.
- Context: The user explicitly preferred a side interface for product details.
- Consequence: Keep product-information UI separate from the 3D scene presentation.

## 2026-12-15 — Shelf price visibility and discounts

- Status: `approved`
- Decision: Customers should be able to see prices while viewing shelves; discounted products should display a discount label (example: 15%).
- Context: Price visibility is part of the shelf-shopping experience.
- Consequence: Shelf/product presentation must support price and discount data.

## 2026-12-15 — Extensible object attributes

- Status: `approved`
- Decision: Object/product attributes should be extensible.
- Context: Additional attributes may be required as the platform evolves.
- Consequence: Avoid rigid data structures that require redesign for each new attribute.

## 2026-12-15 — Customer comments/interactions

- Status: `approved` as future roadmap; excluded from current prototype
- Decision: Customer-to-customer interaction/information exchange may be part of the broader platform, but is not part of the current prototype.
- Context: The user explicitly deferred this feature.
- Consequence: Do not implement it in the prototype. Preserve architectural flexibility only where it does not add unnecessary prototype complexity.

## 2026-12-15 — 2D and 3D shopping choice

- Status: `approved` as future roadmap; excluded from current prototype
- Decision: In a later phase, customers should be able to choose ordinary 2D online shopping or enter the 3D store.
- Additional constraint: Both paths should ultimately use common product data and a shared shopping cart.
- Context: This choice was explicitly deferred beyond the current prototype.
- Consequence: Do not implement the mode selector or cart integration in the current prototype. Avoid architectural choices that prevent shared commerce services later.

## 2026-12-15 — Extension to other environment types

- Status: `approved` as future direction
- Decision: The environment concept should be extensible to other spaces, such as a library.
- Context: The initial environment is a store, but the platform may expand.
- Consequence: Prefer reusable environment abstractions where justified; do not build speculative generalized systems before the store prototype needs them.

## 2026-12-15 — Camera movement constraints

- Status: `approved` as a requirement; exact limits `TBD`
- Decision: Camera movement must be restricted to a defined range.
- Context: The user explicitly requested camera movement limits.
- Consequence: Implement bounded movement once the permitted movement range and camera behavior are defined.

## 2026-12-15 — Proposed frontend and 3D stack

- Status: `proposed`
- Proposal: React + Vite with Three.js, potentially using React Three Fiber.
- Context: Suggested as a browser-based 3D implementation approach.
- Consequence: Not binding. Inspect the repository and obtain user confirmation before treating it as the selected stack.

## 2026-12-15 — Proposed asset workflow

- Status: `proposed`
- Proposal: Blender for 3D asset creation and GLB/GLTF for asset delivery.
- Consequence: Not a confirmed production pipeline.

## 2026-12-15 — Proposed data/backend approach

- Status: `proposed`
- Proposal: Start with JSON for product/object data; consider FastAPI and PostgreSQL in a later backend phase.
- Consequence: Not a confirmed data contract or backend decision.

## 2026-12-15 — Proposed rendering optimization techniques

- Status: `proposed`
- Proposal: Baked lighting, optimized/low-poly assets, level of detail (LOD), 512/1024 textures, and progressive loading. A target around 30 FPS at 1080p was also discussed as a possible prototype target.
- Consequence: These are candidate techniques/targets, not approved acceptance criteria. Validate against actual devices and obtain user approval for measurable targets.

## 2026-12-16 — Persistent project documentation

- Status: `approved`
- Decision: Use `AGENTS.md` as persistent project instructions and maintain `PROJECT_CONTEXT.md`, `CURRENT_STATUS.md`, and `DECISION_LOG.md` as durable project knowledge.
- Context: Conversation compaction failed at the 100-turn limit; the user wants to avoid losing project decisions across sessions.
- Consequence: Update these documents at meaningful milestones and read them at the start of each new session.

## 2026-12-17 — Repository implementation inventory

- Status: `approved` as a factual inventory; no product scope or technology decision changed.
- Context: The user asked to reconcile project documentation with the current repository.
- Findings: The repository contains a native JavaScript/HTML/CSS application using Three.js `0.182.0`, a local Node.js server, a generated navigable store scene, product side panel, and cart. `shop.js` also contains comments and sample comments, which conflicts with the approved 2026-12-15 decision excluding customer comments from the prototype.
- Chosen approach: Record implementation facts and preserve the earlier scope decision; defer any scope change or code removal until the discrepancy is resolved.
- Consequences: Comments and cart are present in code but must not be described as approved prototype requirements. The stack is implemented but had only been proposed in prior documentation; implementation alone does not establish user approval.

## 2026-12-17 — Persistent FastAPI backend integration

- Status: `approved`
- Decision: Add Python/FastAPI + SQLAlchemy + SQLite and integrate the existing plain-JavaScript/Three.js frontend with persistent products, placements, product comments, and guest cart data.
- Context: The user supplied an implementation request requiring preservation of the existing visual frontend while making backend data authoritative.
- Chosen approach: Stable Product IDs and Placement IDs, deterministic idempotent seed data, SQLite persistence, and a guest cart identifier stored in localStorage.
- Alternatives considered: Rebuilding the frontend or leaving authoritative data in JavaScript memory were explicitly excluded.
- Consequences: This supersedes the 2026-12-15 exclusion of product comments for this implementation phase. It does not approve authentication, checkout, live chat, or 2D shopping.

## 2026-12-17 — Visual quality within integrated-graphics budget

- Status: `approved`
- Decision: Improve store visual detail toward the supplied grocery-aisle reference while preserving smooth exploration on ordinary 8 GB integrated-graphics computers.
- Context: The user requested higher visual quality and explicitly prioritized performance on modest hardware.
- Chosen approach: Small procedural floor/package textures, retained instanced geometry, and adaptive render resolution; avoid dynamic shadows and costly post-processing.
- Alternatives considered: Large external texture packs and high-end-only effects would increase loading or GPU cost.
- Consequences: Resolution is capped at 1.0 for devices reporting at most 8 GB memory or four hardware threads, and 1.25 otherwise; it steps down if sampled FPS remains below 28. Target-device performance remains unmeasured.

## 2026-12-17 — Keep established resolution while refining appearance

- Status: `approved`
- Decision: Do not raise resolution or dynamically change it based on device detection for this visual refinement. Preserve the existing balanced/low resolution controls.
- Context: The user clarified that they want a more appealing store appearance rather than higher resolution.
- Chosen approach: Improve package geometry, package/floor artwork, fixtures, and baked contact shading within the existing resolution settings.
- Alternatives considered: Adaptive resolution changes from the preceding entry were specifically declined for this refinement.
- Consequences: This supersedes the adaptive-resolution approach in the previous 2026-12-17 visual-quality entry. Performance must be measured on the actual target hardware; no 8 GB device benchmark is available yet.
