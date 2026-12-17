# PROJECT_CONTEXT.md

## 1. Project overview

The project is a browser-based 3D virtual store intended to provide customers with a realistic store environment that they can explore. The initial deliverable is a prototype focused on the 3D environment, with an architecture that can be extended later.

The experience is intended for desktop and mobile browsers. The project should remain lightweight and run smoothly on modest consumer hardware.

## 2. Goals

- Build a convincing, navigable 3D store environment.
- Allow customers to inspect store shelves and products in a familiar retail layout.
- Keep the experience responsive on desktop and mobile.
- Adapt visual quality to the customer's internet speed and local device performance/loading capability.
- Keep the architecture extensible so later phases can add other spaces (for example, a library or other environments) without rebuilding the foundation.
- Preserve a path toward conventional 2D online shopping alongside the 3D experience.

## 3. Prototype scope

The currently defined prototype scope is the 3D environment itself.

Prototype constraints and requirements:
- Do not implement comments or customer-to-customer interaction in the current prototype.
- Do not implement the future customer choice between ordinary 2D shopping and 3D shopping in the current prototype; that choice belongs to a later development phase.
- Product information should be presented in a side panel/menu beside the 3D view, not as labels floating over or attached to 3D product objects.
- Customers should be able to see prices while viewing shelves.
- Discounted products should have a visible discount indication, such as a `15%` label.
- Object/product attributes should be extensible so additional attributes can be introduced later.
- The prototype should avoid unnecessarily high-end graphics and should not rely on a sequence/collage of static images as a substitute for a navigable 3D scene.
- Camera movement should be constrained to prevent unrealistic or disorienting movement. Exact camera limits are TBD.

## 4. Future roadmap (not current prototype scope)

These are future capabilities discussed for the broader platform. They must not be treated as approved prototype work unless the user explicitly changes scope.

- Let customers choose between conventional 2D online shopping and entering the 3D store.
- Both shopping modes should ultimately use the same product data and shopping cart.
- Customer-to-customer interaction or information exchange.
- Extension of the environment framework to other spaces such as a library.
- Further interaction and commerce features to be specified later.

## 5. User experience and visual design constraints

- The target is a real-looking retail environment, not an abstract grid of product images.
- The scene should be an actual navigable 3D environment.
- Product details belong in a side menu/panel, rather than being rendered as text directly on 3D objects.
- Shelf prices must remain visible to the customer.
- Discounted products need a clear discount marker.
- Camera movement must be bounded; exact permitted movement, camera height, field of view, and rotation limits have not yet been finalized.
- The visual quality should be balanced against loading time and runtime performance.

## 6. Performance and hardware constraints

Known target constraints:
- The application should be lightweight.
- It should run smoothly on a computer with 8 GB RAM and ordinary integrated Intel graphics of approximately 2 GB shared/dedicated graphics capacity as described in the discussion.
- Desktop and mobile are target platforms.
- Visual quality should adapt to network speed and the customer's computer performance/loading speed.

Unconfirmed performance targets:
- Exact minimum frame rate: TBD.
- Exact supported screen resolutions: TBD.
- Exact device/browser compatibility matrix: TBD.
- Exact network thresholds and quality tiers: TBD.
- Exact maximum initial download size: TBD.

## 7. Technology and architecture

### Confirmed
No specific rendering framework, frontend framework, backend framework, database, or asset pipeline has been confirmed as a final user-approved implementation decision in the retrieved project discussion.

### Discussed proposals (not confirmed decisions)
The following were proposed as possible technologies/approaches:
- React + Vite for the frontend.
- Three.js, potentially through React Three Fiber, for browser-based 3D rendering.
- Blender for creating 3D assets, exported as GLB/GLTF.
- JSON as an initial way to represent product/object data.
- FastAPI and PostgreSQL for a possible later backend.
- Baked lighting, optimized/low-poly assets, level of detail (LOD), 512/1024 textures, and progressive loading as possible optimization techniques.

These are proposals only. Do not treat them as mandatory or already implemented without checking the repository and obtaining user approval.

### Architectural principles
- Keep product/object attributes extensible.
- Keep 3D presentation concerns separate from product data.
- Plan for future 2D and 3D shopping experiences to share product data and cart functionality.
- Avoid coupling future environment types (store, library, etc.) so tightly that adding a new environment requires rewriting the whole application.
- Design adaptive quality as a controlled set of quality levels or scalable settings, but exact implementation is TBD.

## 8. Project implementation status

Repository inspection on 2026-12-17 confirms a working browser-based Three.js implementation. This describes code found in the repository and does not, by itself, approve a change to the product scope or finalize a technology decision.

- Front end: native JavaScript ES modules, HTML, and CSS; Three.js `0.182.0` is the only declared runtime dependency. A small Node.js HTTP server serves the app locally.
- The Three.js scene contains three double-sided shelf banks, 648 generated product instances, 216 shelf price tags, sample prices, and 20% discount tags. The scene uses instanced geometry, simple lighting, and a pixel-ratio cap.
- Navigation implements keyboard, mouse, and touch controls, a fixed 1.65 m eye height, and collision boundaries. A quality selector lowers render pixel ratio.
- Product selection opens a side panel with details; a cart with quantity controls is also implemented.
- The current code additionally implements customer comments in the product panel. This conflicts with the approved prototype scope in section 3 and the 2026-12-15 decision below. The code's presence is not approval to include comments; resolve this before treating the prototype as scope-compliant.
- The actual app is a generated 3D scene rather than a static image sequence. README describes the layout and controls. Runtime performance on the specified Intel graphics target has not been measured.

See `CURRENT_STATUS.md` for the inspected file list, verification state, and unresolved scope conflict.

## 9. Open questions

- What is the current prototype milestone and active development task?
- Does the user approve native JavaScript + Three.js as the selected technology stack, given that this is what the repository currently implements?
- Should the current standalone cart remain in the prototype, given that shared 2D/3D cart functionality is future roadmap?
- How should the existing comments feature be brought into alignment with the approved scope excluding comments?
- What are the exact camera movement constraints?
- What quality tiers should be used for network and device adaptation?
- What are the required mobile controls and navigation gestures?
- What are the target browsers and minimum device specifications?
- What is the initial asset-loading and caching strategy?
- What are the exact acceptance criteria for prototype completion?
