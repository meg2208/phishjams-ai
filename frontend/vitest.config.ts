import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  test: {
    // Switch to "jsdom" (and install the jsdom dep) when we add React component tests.
    environment: "node",
  },
});
