import type { MetadataRoute } from "next"

export default function manifest(): MetadataRoute.Manifest {
  return {
    id: "/",
    name: "TrueTally",
    short_name: "TrueTally",
    description: "One place for every receipt, warranty, return deadline and subscription.",
    start_url: "/app",
    scope: "/",
    display: "standalone",
    background_color: "#101215",
    theme_color: "#101215",
    categories: ["productivity", "finance", "shopping"],
    icons: [
      { src: "/icons/icon-192.png", sizes: "192x192", type: "image/png", purpose: "any" },
      { src: "/icons/icon-512.png", sizes: "512x512", type: "image/png", purpose: "any" },
      { src: "/icons/icon-maskable-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
    ],
    shortcuts: [
      { name: "Add purchase", url: "/app/add" },
      { name: "Search purchases", url: "/app/search" },
    ],
  }
}
