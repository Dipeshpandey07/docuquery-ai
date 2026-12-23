import type { ReactNode } from "react";
import "./globals.css";

export const metadata = {
  title: "DocuQuery AI",
  description: "Ask questions about your documents and see the page behind each answer.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
