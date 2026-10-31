import type { Metadata } from 'next';
import './globals.css';
export const metadata: Metadata = {
  title: 'Sahyog Care — Your care, connected',
  description: 'Private synthetic healthcare workflow demonstration',
};
export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
