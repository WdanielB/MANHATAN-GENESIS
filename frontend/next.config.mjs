/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  // three.js se transpila para evitar problemas de ESM en el server bundle
  transpilePackages: ["three"],
};

export default nextConfig;
