const nextConfig = {
  distDir: process.env.SYSGEC_NEXT_DIST_DIR || ".next",
  experimental: { serverActions: { bodySizeLimit: "11mb" } },
};

export default nextConfig;
