import { resolve } from "node:path";
import babel from "@rolldown/plugin-babel";
import tailwindcss from "@tailwindcss/vite";
import { tanstackRouter } from "@tanstack/router-plugin/vite";
import react, { reactCompilerPreset } from "@vitejs/plugin-react";
import { defineConfig, type Plugin } from "vite";

const APP_URL = "https://app.serch.localtest.me:8443";

/** Prints the address served by Caddy, the only one the API accepts. */
function printAppUrl(): Plugin {
  return {
    name: "print-app-url",
    configureServer(server) {
      server.printUrls = () =>
        server.config.logger.info(`  ➜  Open:    ${APP_URL}/`);
    },
  };
}

export default defineConfig({
  plugins: [
    tanstackRouter({ target: "react", autoCodeSplitting: true }),
    react(),
    babel({ presets: [reactCompilerPreset()] }),
    tailwindcss(),
    printAppUrl(),
  ],
  resolve: {
    alias: {
      "@": resolve(import.meta.dirname, "./src"),
      "react-native": "react-native-web",
    },
  },
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    allowedHosts: [new URL(APP_URL).hostname],
  },
});
