import { statSync } from "node:fs";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

function publicBrandAsset(...filenames: string[]) {
  for (const filename of filenames) {
    const file = statSync(new URL(`./public/${filename}`, import.meta.url), { throwIfNoEntry: false });
    if (file?.isFile()) {
      return `/${filename}?v=${Math.trunc(file.mtimeMs)}`;
    }
  }
  return "/trustlens.svg";
}

export default defineConfig({
  server: {
    proxy: { "/api/v1": process.env.TRUSTLENS_API_ORIGIN ?? "http://127.0.0.1:8000" },
  },
  plugins: [
    react(),
    {
      name: "trustlens-brand-assets",
      transformIndexHtml() {
        return [
          { tag: "link", attrs: { rel: "icon", href: publicBrandAsset("favicon.png", "favicon.ico") } },
          { tag: "meta", attrs: { name: "trustlens-logo", content: publicBrandAsset("logo.png") } },
        ];
      },
    },
  ],
});
