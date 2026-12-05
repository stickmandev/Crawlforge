import type { Metadata } from "next";
import { Outfit, IBM_Plex_Mono } from "next/font/google";
import { Shell } from "@/components/Shell";
import "./globals.css";

const outfit = Outfit({
  subsets: ["latin"],
  variable: "--font-outfit",
});

const plexMono = IBM_Plex_Mono({
  subsets: ["latin"],
  weight: ["400", "500"],
  variable: "--font-mono",
});

export const metadata: Metadata = {
  title: "CrawlForge",
  description: "Operational dashboard for CrawlForge scraping jobs and proxies",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className={`${outfit.variable} ${plexMono.variable}`}>
        <style>{`
          :root {
            --sans: var(--font-outfit), "Outfit", sans-serif;
            --mono: var(--font-mono), "IBM Plex Mono", monospace;
          }
        `}</style>
        <Shell>{children}</Shell>
      </body>
    </html>
  );
}
