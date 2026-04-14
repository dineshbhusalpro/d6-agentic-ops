FROM node:20-slim

WORKDIR /app

COPY package-lock.json package.json ./
RUN npm ci

COPY . .

EXPOSE 5173

CMD ["npx", "vite", "--host", "0.0.0.0", "--port", "5173"]
