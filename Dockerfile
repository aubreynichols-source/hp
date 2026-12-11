FROM node:22-alpine
WORKDIR /app
COPY package*.json ./
RUN npm ci --omit=dev
COPY server.js ./
COPY server ./server
COPY tools/pages/skins.js ./tools/pages/skins.js
COPY public ./public
ENV NODE_ENV=production PORT=3000
EXPOSE 3000
RUN mkdir -p /app/data && chown -R node:node /app/data
USER node
CMD ["node", "server.js"]
