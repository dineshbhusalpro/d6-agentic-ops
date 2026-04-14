# Stage 1: Build TypeScript
FROM node:20-slim AS builder

WORKDIR /app

# Copy package files first for layer caching
COPY package*.json ./

# Install ALL deps (including dev) — tsc is a devDependency
RUN npm install

# Copy source and build
COPY . .
RUN npm run build

# Stage 2: Production image
FROM node:20-slim

WORKDIR /app

COPY package*.json ./

# Production deps only in final image
RUN npm install --omit=dev

# Copy compiled output from builder
COPY --from=builder /app/dist ./dist

EXPOSE 3001

CMD ["node", "dist/server.js"]
