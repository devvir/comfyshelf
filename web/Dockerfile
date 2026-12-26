# The page: built here (type-check, lint, bundle), then served by nginx, which passes /api, /file and /thumb
# on to the API. Everything it needs is in the image: what runs is what was built.
FROM node:26.15.1-alpine@sha256:5f34ae846dc28d3666d2929d94301a3cf79ca946c36f467525ee869dfb171e33 AS build
WORKDIR /web
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
COPY --from=docs . /docs
RUN npm run build

FROM nginx:1.31.0-alpine@sha256:2f07d83bf561b506400dc183b1b2003803e39efbd22451f848adaba14d28c7c7
COPY --from=build /web/dist /usr/share/nginx/html
COPY docker/default.conf.template /etc/nginx/templates/default.conf.template
ENV PORT=8765 HOST=127.0.0.1 API_URL=http://127.0.0.1:8764
