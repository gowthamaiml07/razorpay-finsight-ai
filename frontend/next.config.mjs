import { dirname } from "node:path";
import { fileURLToPath } from "node:url";

const root = dirname(fileURLToPath(import.meta.url));

/** @type {import('next').NextConfig} */
const backendUrl = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8010";

const directApi = process.env.NEXT_PUBLIC_DIRECT_API === "true";
if (directApi && (!process.env.NEXT_PUBLIC_API_BASE_URL || !/^https:\/\/[^/?#]+$/i.test(backendUrl))) {
  throw new Error("Direct cloud API mode requires an HTTPS backend origin.");
}

const nextConfig = {
  output: process.env.FINSIGHT_STANDALONE === "true" ? "standalone" : undefined,
  reactStrictMode: true,
  poweredByHeader: false,
  devIndicators: false,
  experimental: {
    // The gateway can spend 30 seconds each on planning, generation and schema repair.
    proxyTimeout: 100_000,
  },
  turbopack: {
    root,
  },
  async rewrites() {
    if (directApi) return [];
    return {
      beforeFiles: [
        { source: "/api/v1/:path*", destination: `${backendUrl}/api/v1/:path*` },
        { source: "/health", destination: `${backendUrl}/health` },
      ],
    };
  },
};

export default nextConfig;
