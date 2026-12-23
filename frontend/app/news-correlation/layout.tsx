export default function NewsCorrelationLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <div className="min-h-screen bg-canvas text-white">
      {children}
    </div>
  );
}
