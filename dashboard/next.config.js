/** @type {import('next').NextConfig} */
const nextConfig = {
  output: "export",
  ...(process.env.NEXT_PUBLIC_GEKKO_DEMO === "1" ? { distDir: "out-web" } : {}),
  outputFileTracingRoot: __dirname,
  images: { unoptimized: true },
  trailingSlash: true
};
module.exports = nextConfig;
