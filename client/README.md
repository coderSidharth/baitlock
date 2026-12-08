# Baitlock dashboard

Next.js App Router dashboard with React, TypeScript, Tailwind CSS, and locally bundled fonts.

Follow the repository [setup and deployment guide](../README.md). From this directory, use `npm ci`, then `npm run dev`. Verification commands are `npm run lint`, `npx tsc --noEmit`, and `npm run build`; `npm run start` serves the production build.

Copy `.env.example` to `.env.local`. `NEXT_PUBLIC_API_URL` is the browser-reachable API origin without `/api/v1`, and is embedded during builds. It must contain no credentials. Optional `BACKEND_INTERNAL_URL` controls the server's API rewrite destination.

Keep `public/baitlock-extension.zip`: dashboard download links use it. Rebuild it with `../scripts/build_extension.py` for your deployment before building the dashboard. Bundled font notices are in [`app/fonts/`](app/fonts/).
