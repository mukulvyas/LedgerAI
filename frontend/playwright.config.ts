import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./tests",
  timeout: 30000,
  use: {
    baseURL: "http://127.0.0.1:4173",
    viewport: { width: 390, height: 844 },
  },
  webServer: [
    {
      command:
        "cd ../backend && .venv/bin/uvicorn ledgerai.main:app --host 127.0.0.1 --port 8000",
      url: "http://127.0.0.1:8000/healthz",
      reuseExistingServer: true,
    },
    {
      command: "VITE_API_BASE_URL=http://127.0.0.1:8000 npm run preview -- --host 127.0.0.1 --port 4173",
      port: 4173,
      reuseExistingServer: true,
    },
  ],
});
