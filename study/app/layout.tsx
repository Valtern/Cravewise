import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "CraveWise Taste Study",
  description:
    "A key-protected recipe study. Find what fits your craving and share your own feedback.",
  robots: { index: false, follow: false },
  icons: {
    icon: "/favicon.svg",
    shortcut: "/favicon.svg",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="antialiased">{children}</body>
    </html>
  );
}
