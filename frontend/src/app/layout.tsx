import type { Metadata } from "next";
import localFont from "next/font/local";
import type { ReactNode } from "react";
import "./globals.css";

const dmSans = localFont({ src: "./assets/dm-sans.ttf", weight: "100 1000", variable: "--bundled-ui", display: "swap" });

export const metadata: Metadata = {
  title: "DoubtMap",
  description: "A voice-first classroom feedback prototype.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return <html lang="en" className={dmSans.variable}><body>{children}</body></html>;
}
