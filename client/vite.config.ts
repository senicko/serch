import { resolve } from "node:path";
import babel from "@rolldown/plugin-babel";
import tailwindcss from "@tailwindcss/vite";
import { tanstackRouter } from "@tanstack/router-plugin/vite";
import react, { reactCompilerPreset } from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [
    tanstackRouter({ target: "react", autoCodeSplitting: true }),
    react(),
    babel({ presets: [reactCompilerPreset()] }),
    tailwindcss(),
  ],
  resolve: {
    alias: {
      "@": resolve(import.meta.dirname, "./src"),
      "react-native": "react-native-web",
    },
  },
  server: {
    host: "localhost",
    port: 5173,
    strictPort: true,
  },
  test: {
    environment: "jsdom",
    testTimeout: 20_000,
    setupFiles: "./tests/support/setup.ts",
    server: { deps: { inline: ["react-native-enriched-markdown"] } },
    alias: [
      {
        find: /^react-native-enriched-markdown$/,
        replacement: "react-native-enriched-markdown/lib/module/index.web.js",
      },
    ],
    env: { VITE_API_URL: "https://api.example.com" },
    restoreMocks: true,
    unstubGlobals: true,
  },
});
