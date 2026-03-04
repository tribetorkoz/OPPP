import { defineConfig } from 'next'
import path from 'path'

const nextConfig = {
  experimental: {
    serverActions: {
      bodySizeLimit: '10mb',
    },
  },
  sassOptions: {
    includePaths: [path.join(__dirname, 'styles')],
  },
}

export default defineConfig(nextConfig)
