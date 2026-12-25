# Seraphany Archive storefront

React, TypeScript and Vite. Setup, commands and the project layout are in the [main README](../README.md).

- `src/services/api.ts` is the only file that talks to the backend.
- `src/services/queryKeys.ts` holds the cache keys. After changing data, invalidate `products.all`,
  `orders.all` or `admin.all` so that every page showing it reloads.
- Pages that need a login go inside `ProtectedRoute` in `src/App.tsx`.
- Styling is described in [CSS_ORGANIZATION.md](CSS_ORGANIZATION.md).
