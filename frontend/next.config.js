/** @type {import('next').NextConfig} */
const isMobileBuild = process.env.MOBILE_BUILD === "true";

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
      }),
};

module.exports = nextConfig;
