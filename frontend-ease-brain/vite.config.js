/* eslint-env node */
/* global process */
import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

import path from "path";
import { fileURLToPath } from 'url';

// https://vite.dev/config/
export default defineConfig(({ mode }) => {
  // Load env and allow VITE_BASE_URL to override proxy target
  const env = loadEnv(mode, process.cwd(), "");
  // VITE_BASE_URL may include a trailing `/api` — strip it for proxy target
  const rawBase = env.VITE_BASE_URL || "/api";
  const apiTarget = rawBase.replace(/\/api\/?$/, "");
  // Provide __dirname equivalent for ESM
  const __dirname = path.dirname(fileURLToPath(import.meta.url));

  return {
    plugins: [react(), tailwindcss()],
    resolve: {
      alias: {
        "@": path.resolve(__dirname, "./src"),
      },
    },
    // In production builds, output to dist/ (default).
    // The backend's render.yaml buildCommand copies dist/ into
    // backend-ease-brain/public/ so Flask can serve the SPA.
    build: {
      outDir: path.resolve(__dirname, "dist"),
      emptyOutDir: true,
      // Optimize chunk splitting for better caching
      rollupOptions: {
        output: {
          manualChunks: {
            'vendor-react': ['react', 'react-dom', 'react-router-dom'],
            'vendor-redux': ['@reduxjs/toolkit', 'react-redux', 'redux-persist'],
            'vendor-ui': ['@radix-ui/react-checkbox', '@radix-ui/react-label', '@radix-ui/react-radio-group', '@radix-ui/react-select', '@radix-ui/react-slot', '@radix-ui/react-switch', '@radix-ui/react-tooltip'],
            'vendor-charts': ['recharts', '@nivo/core'],
            'vendor-utils': ['axios', 'clsx', 'tailwind-merge', 'zod', 'moment-timezone'],
            'vendor-pdf': ['jspdf'],
            'vendor-dnd': ['react-dnd', 'react-dnd-html5-backend'],
            'vendor-calendar': ['react-big-calendar'],
          },
          chunkFileNames: 'assets/js/[name]-[hash].js',
          entryFileNames: 'assets/js/[name]-[hash].js',
          assetFileNames: (assetInfo) => {
            const info = assetInfo.name.split('.');
            const ext = info[info.length - 1];
            if (/\.(png|jpe?g|gif|svg|webp|ico)$/.test(assetInfo.name)) {
              return `assets/images/[name]-[hash].${ext}`;
            }
            if (/\.(woff2?|ttf|eot)$/.test(assetInfo.name)) {
              return `assets/fonts/[name]-[hash].${ext}`;
            }
            return `assets/[ext]/[name]-[hash].${ext}`;
          },
        },
      },
      // Enable minification
      minify: 'esbuild',
      cssCodeSplit: true,
      sourcemap: false,
    },
    server: {
      hmr: {
        host: "127.0.0.1",
        port: 5173,
        protocol: "ws",
      },
      proxy: {
        // Proxy all /api requests to the backend
        "/api": {
          target: apiTarget || "http://localhost:5500",
          changeOrigin: true,
          secure: false,
        },
        // Proxy all /community requests to the backend
        "^/community": {
          target: apiTarget || "http://localhost:5500",
          changeOrigin: true,
          rewrite: (path) => path,
        },
      },
      historyApiFallback: true,
    },
  };
});
