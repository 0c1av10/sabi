export const viewport = { viewportFit: "cover" };

export default function PanelLayout({ children }: { children: React.ReactNode }) {
  return <main className="panel mx-auto max-w-5xl p-4 pb-[calc(5rem+env(safe-area-inset-bottom))] md:p-6">{children}</main>;
}
