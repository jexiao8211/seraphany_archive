# Build stage
FROM node:22-alpine AS builder
WORKDIR /app

COPY package*.json ./
RUN npm ci

COPY . .

# Vite writes the API address into the built files, so it has to be known here, not at run time.
# On Railway, set it under Variables.
ARG VITE_API_BASE_URL
RUN test -n "$VITE_API_BASE_URL" || echo "WARNING: VITE_API_BASE_URL is not set"
RUN npm run build

# Production stage
FROM node:22-alpine
WORKDIR /app

RUN npm install -g serve

COPY --from=builder /app/dist ./dist
COPY entrypoint.sh ./
RUN chmod +x entrypoint.sh

EXPOSE 8080
ENTRYPOINT ["/app/entrypoint.sh"]
