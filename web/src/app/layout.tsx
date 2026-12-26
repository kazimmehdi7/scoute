import type { Metadata, Viewport } from "next";
import "@fontsource/public-sans/400.css";
import "@fontsource/public-sans/500.css";
import "@fontsource/public-sans/600.css";
import "@fontsource/public-sans/700.css";
import "@fontsource/public-sans/800.css";
import "./globals.css";
import { AuthProvider } from "@/components/AuthProvider";

const title = "Scoute: know if a product makes money before you order it";
const description = "Profit per sale after import duty, platform fees, ads and returns, the most you can pay your supplier, and an alert when it changes.";

export const metadata: Metadata = {
  title: { default: title, template: "%s | Scoute" },
  description,
  metadataBase: new URL(process.env.NEXT_PUBLIC_SITE_URL || "http://localhost:3000"),
  authors: [{ name: "Kazim Mehdi" }],
  openGraph: { title, description, siteName: "Scoute", type: "website" },
};

export const viewport: Viewport = { width: "device-width", initialScale: 1, viewportFit: "cover", themeColor: "#F6F4EF" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="font-sans">
      <body className="min-h-screen bg-paper text-ink antialiased">
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}
