# syntax=docker/dockerfile:1
# Production image: static build served by nginx, which also proxies /api and
# /static to the backend. Same-origin deployment, so no CORS configuration.
FROM node:20-alpine AS deps
WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci

FROM node:20-alpine AS builder
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY frontend/ ./
# `src/constants/value-types.ts` imports ../../../shared/value-types.json, which
# resolves to /shared inside the image.
COPY shared/ /shared/
# Relative URL: the browser calls the same host that served the page.
ENV VITE_API_URL=/api
RUN npm run build

FROM nginx:1.27-alpine AS runner
COPY frontend/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=builder /app/dist /usr/share/nginx/html
EXPOSE 80
