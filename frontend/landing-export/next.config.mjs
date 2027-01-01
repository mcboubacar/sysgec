const basePath = process.env.SYSGEC_PAGES_BASE_PATH ?? "/sysgec";

/** @type {import('next').NextConfig} */
const config = {
  basePath,
  output: "export",
  trailingSlash: true,
  images: { unoptimized: true },
};

export default config;
