import { fileURLToPath } from "node:url";

const config = {
  output: "standalone",
  outputFileTracingRoot: fileURLToPath(new URL(".", import.meta.url)),
  poweredByHeader: false,
  experimental: { cpus: 2 },
  async rewrites() {
    return [{ source: "/api/:path*", destination: (process.env.API_ORIGIN || "http://127.0.0.1:8000") + "/:path*" }];
  },
};
export default config;
