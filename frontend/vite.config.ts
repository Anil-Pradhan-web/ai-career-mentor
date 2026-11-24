import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import path from 'path'

// https://vitejs.dev/config/
export default defineConfig(({ mode }) => {
  // Third arg '' loads every var (not just VITE_*), so the legacy
  // NEXT_PUBLIC_* fallbacks declared in src/vite-env.d.ts still resolve.
  const env = loadEnv(mode, __dirname, '')

  const apiUrl = env.VITE_API_URL || env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'
  const wsUrl = env.VITE_WS_URL || env.NEXT_PUBLIC_WS_URL || ''
  const googleClientId = env.VITE_GOOGLE_CLIENT_ID || env.NEXT_PUBLIC_GOOGLE_CLIENT_ID || ''

  return {
    plugins: [react()],
    resolve: {
      alias: {
        '@': path.resolve(__dirname, './src'),
      },
    },
    server: {
      port: 3000,
      open: true,
    },
    preview: {
      port: 3000,
    },
    define: {
      // Safety net for third-party bundles that still read `process.env`:
      // the browser has no `process` global, so substitute it at build time
      // instead of letting them throw `ReferenceError: process is not defined`.
      'process.env': JSON.stringify({
        NODE_ENV: mode,
        NEXT_PUBLIC_API_URL: apiUrl,
        NEXT_PUBLIC_WS_URL: wsUrl,
        NEXT_PUBLIC_GOOGLE_CLIENT_ID: googleClientId,
      }),
    },
  }
})
