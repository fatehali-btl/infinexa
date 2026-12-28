import react from '@vitejs/plugin-react';
import { defineConfig, type Plugin } from 'vite';
import brand from '../src/infinexa/brand.json' with { type: 'json' };

/** Writes the name of the product into the page and into the description that a browser needs to install it. */
const branded: Plugin = {
  name: 'branded',
  transformIndexHtml: (page) => page.replaceAll('%BRAND_NAME%', brand.name).replaceAll('%BRAND_DESCRIPTION%', brand.description),
  generateBundle() {
    const icons = [{ src: '/icon.png', sizes: '256x256', type: 'image/png' }];
    const source = JSON.stringify({ id: '/', name: brand.name, short_name: brand.name, description: brand.description, start_url: '/', display: 'standalone', icons });
    this.emitFile({ type: 'asset', fileName: 'manifest.webmanifest', source });
  },
};

export default defineConfig({
  plugins: [react(), branded],
  build: { outDir: 'dist', emptyOutDir: true, chunkSizeWarningLimit: 900, license: { fileName: 'licences.md' } },
});
