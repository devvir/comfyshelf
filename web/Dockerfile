# The page: built here (type-check, lint, bundle), then served by nginx, which passes /api, /file and /thumb
# on to the API. Everything it needs is in the image: what runs is what was built.
FROM node:22.24.0-alpine@sha256:2dcba0c1231f6aeb65339ab6c76a46f4c1e5f697de5a48243abdcbf50edbc498 AS build
WORKDIR /web
# the video editor's page (editor/web, a package of its own, with its own dependencies; React is this app's)
COPY --from=editor . /editor/web
RUN cd /editor/web && npm ci --omit=dev --no-audit --no-fund
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
COPY --from=docs . /docs
RUN npm run build

FROM nginx:1.29.8-alpine@sha256:5616878291a2eed594aee8db4dade5878cf7edcb475e59193904b198d9b830de
COPY --from=build /web/dist /usr/share/nginx/html
COPY docker/default.conf.template /etc/nginx/templates/default.conf.template
ENV PORT=8765 HOST=127.0.0.1 API_URL=http://127.0.0.1:8764
