/** @type {import('next').NextConfig} */
const nextConfig = {
  output: 'standalone',
  // Disable telemetry for offline use
  env: {
    NEXT_TELEMETRY_DISABLED: '1',
  },
  images: {
    // Allow images from local MinIO and any HTTPS source
    remotePatterns: [
      { protocol: 'http',  hostname: 'localhost' },
      { protocol: 'http',  hostname: 'minio' },
      { protocol: 'https', hostname: '**' },
    ],
    // Don't optimize images that come from local storage
    unoptimized: process.env.NODE_ENV === 'development',
  },
  // Disable powered-by header
  poweredByHeader: false,
  // Strict mode for better error catching
  reactStrictMode: true,
  experimental: {
    optimizePackageImports: ['lucide-react', 'framer-motion'],
  },
}

module.exports = nextConfig
