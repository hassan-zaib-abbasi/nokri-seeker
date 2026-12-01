import { fileURLToPath, URL } from 'node:url';
import react from '@vitejs/plugin-react';
import { loadEnv } from 'vite';
import { defineConfig } from 'vitest/config';

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '');
  const required = ['VITE_DEV_PORT', 'VITE_API_PROXY_TARGET', 'VITE_API_BASE_URL'];
  const missing = required.filter((key) => !env[key]);
  if (missing.length) {
    throw new Error(`Missing frontend env values: ${missing.join(', ')}. See .env.example`);
  }
  const apiPrefix = new URL(env.VITE_API_BASE_URL!, 'http://placeholder').pathname;

  return {
    plugins: [react()],
    resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
    server: {
      port: Number(env.VITE_DEV_PORT),
      strictPort: true,
      proxy: { [apiPrefix]: { target: env.VITE_API_PROXY_TARGET, changeOrigin: false } },
    },
    test: { environment: 'jsdom', globals: false },
  };
});
