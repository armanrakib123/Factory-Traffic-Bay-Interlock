import "./globals.css";

export const metadata = {
  title: "Factory Traffic & Bay Interlock Console",
  description: "Industrial IoT Operator Dashboard for CSI Smart Tech Traffic Interlock",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body className="min-h-screen antialiased bg-[#090d16] text-slate-100">
        {children}
      </body>
    </html>
  );
}
