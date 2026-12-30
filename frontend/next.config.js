/** @type {import('next').NextConfig} */
const isMobileBuild = process.env.MOBILE_BUILD === "true";

// Yalnız geliştirme: DEV_API_PROXY verilirse /live/* istekleri o sunucuya aktarılır (yerelde CORS'a takılmadan canlı veri).
const devApiProxy = process.env.NODE_ENV === "development" ? process.env.DEV_API_PROXY : undefined;

const nextConfig = {
  reactStrictMode: true,
  ...(isMobileBuild ? { output: "export", trailingSlash: true } : {}),
  typescript: {
    ignoreBuildErrors: true,
  },
  eslint: {
    ignoreDuringBuilds: true,
  },
  images: {
    unoptimized: true,
  },
  ...(isMobileBuild
    ? {}
    : {
        async redirects() {
          return [];
        },
        async rewrites() {
          return devApiProxy ? [{ source: "/live/:path*", destination: `${devApiProxy}/:path*` }] : [];
        },
      }),
};

module.exports = nextConfig;
