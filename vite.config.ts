import { defineConfig } from "vite";
import { tanstackStart } from "@tanstack/react-start/plugin/vite";
import viteReact from "@vitejs/plugin-react";
import tsconfigPaths from "vite-tsconfig-paths";

export default defineConfig({
  server: {
    host: "0.0.0.0",
    port: 3000,
    // Arena previews use a host under e2b.app; localhost remains allowed by Vite by default.
    allowedHosts: [".e2b.app"],
  },
  optimizeDeps: {
    exclude: ["pdfjs-dist"],
  },
  ssr: {
    noExternal: ["pdfjs-dist"],
  },
  plugins: [
    tsconfigPaths(),
    tanstackStart({
      srcDirectory: "src",
      router: {
        routesDirectory: "routes",
      },
    }),
    viteReact(),
  ],
});
