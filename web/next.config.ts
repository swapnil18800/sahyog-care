import type { NextConfig } from 'next';
const config: NextConfig = {
  // Keep the bounded 20 MiB WAV intact and allow both synchronous AI stages.
  experimental: { proxyClientMaxBodySize: '22mb', proxyTimeout: 300000 },
  async rewrites() {
    return [
      {
        source: '/api/:path*',
        destination: `${process.env.API_ORIGIN || 'http://127.0.0.1:8000'}/api/:path*`,
      },
    ];
  },
};
export default config;
