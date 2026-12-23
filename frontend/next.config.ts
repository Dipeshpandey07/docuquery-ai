import type { NextConfig } from "next";

// The app has no server code of its own, so it is built as static files.
const config: NextConfig = { output: "export" };

export default config;
