FROM mcr.microsoft.com/playwright:v1.64.1-noble
WORKDIR /tests
ENV PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY playwright.config.mjs answer-receipt.mjs microphone-fixture.mjs *.spec.mjs ./
RUN node microphone-fixture.mjs
CMD ["npm", "test"]
