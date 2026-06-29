import type { NextConfig } from "next";
import { networkInterfaces } from "node:os";

const envAllowedDevOrigins =
  process.env.NEXT_ALLOWED_DEV_ORIGINS?.split(",")
    .map((origin) => origin.trim())
    .filter(Boolean) ?? [];

const localNetworkOrigins = Object.values(networkInterfaces()).flatMap(
  (networks) =>
    (networks ?? [])
      .filter((network) => network.family === "IPv4" && !network.internal)
      .map((network) => network.address),
);

const nextConfig: NextConfig = {
  allowedDevOrigins: Array.from(
    new Set(["192.168.149.20", ...localNetworkOrigins, ...envAllowedDevOrigins]),
  ),
  turbopack: {
    root: process.cwd(),
  },
};

export default nextConfig;
