# Construit l'application puis la sert avec Caddy (contexte : racine du dépôt).
FROM node:24-alpine AS web
WORKDIR /web
COPY web/package.json web/package-lock.json* ./
RUN if [ -f package-lock.json ]; then npm ci; else npm install; fi
COPY web/ .
RUN npm test && npm run build

FROM caddy:2
COPY --from=web /web/dist /srv
