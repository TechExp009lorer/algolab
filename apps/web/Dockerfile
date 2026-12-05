# syntax=docker/dockerfile:1.7
# AlgoLab web (Next.js standalone server).
# Build context: repository root   (docker build -f apps/web/Dockerfile .)

FROM node:22-alpine AS deps
WORKDIR /repo
COPY package.json package-lock.json ./
COPY apps/web/package.json apps/web/package.json
COPY packages/shared/package.json packages/shared/package.json
COPY tests/e2e/package.json tests/e2e/package.json
RUN --mount=type=cache,target=/root/.npm npm ci --workspace @algolab/web --include-workspace-root --no-audit --no-fund

FROM node:22-alpine AS builder
WORKDIR /repo
ENV NEXT_TELEMETRY_DISABLED=1
COPY --from=deps /repo/node_modules ./node_modules
COPY package.json package-lock.json ./
COPY packages/shared ./packages/shared
COPY apps/web ./apps/web
# npm keeps version-conflicting packages inside the workspace's own node_modules
COPY --from=deps /repo/apps/web/node_modules ./apps/web/node_modules
RUN npm run build --workspace @algolab/web

FROM node:22-alpine AS runner
WORKDIR /app
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PORT=3100 \
    HOSTNAME=0.0.0.0 \
    API_INTERNAL_URL=http://api:8000
RUN addgroup -S -g 10001 nodejs && adduser -S -u 10001 -G nodejs nextjs
COPY --from=builder --chown=nextjs:nodejs /repo/apps/web/.next/standalone ./
COPY --from=builder --chown=nextjs:nodejs /repo/apps/web/.next/static ./apps/web/.next/static
COPY --from=builder --chown=nextjs:nodejs /repo/apps/web/public ./apps/web/public
USER nextjs
EXPOSE 3100
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD wget -qO- http://127.0.0.1:3100/ >/dev/null || exit 1
CMD ["node", "apps/web/server.js"]
