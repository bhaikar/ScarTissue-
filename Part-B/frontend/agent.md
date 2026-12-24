# Part B · Frontend

## Purpose

This Vite project hosts the React and TypeScript incident workspace. It displays Part B API results for synthetic incidents and deployment manifests. The [source guide](src/agent.md) covers the browser flow.

Use `package.json` and `package-lock.json` here for dependency changes. `vite.config.ts` enables React and `tsconfig.json` defines strict checking. The default API base is `http://localhost:8000/api`. Set `VITE_API_URL` with the API prefix when changing targets. Keep secrets off the client.

## Verification

Run `npm ci` for a clean installation in `Part-B/frontend/`. Use `node node_modules/typescript/bin/tsc --noEmit --project tsconfig.json` for types or `npm run build` for the production bundle. For interactive checks, start the [backend](../backend/agent.md) with a fresh demo database and run `npm run dev` here.

## Current checkpoint

Phase 5.3. The workspace compares diagnoses, shows the saved offline curve and confirms demo resets. TypeScript, production build and Chromium checks passed from 320 to 1440 pixels.

The UI uses plain CSS, inline TypeScript types and the Part B fake diagnosis service. Use Reset demo only with a disposable database. Confirm the learning curve is unchanged and the incident timeline is cleared. Check a correction from INC-017 against INC-101, verify the timeline after refresh, and test proposal, preview, approval, rejection and disabling on a disposable database. Check the checkout and search examples plus the safe control.

Work on the frontend separately. Update all affected guides and commit, push and verify every checkpoint under the [main procedure](../../agent.md#every-checkpoint) and [Part B guide](../agent.md).
