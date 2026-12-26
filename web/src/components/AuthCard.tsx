import { Logo } from "./ui";

export function AuthCard({ title, children, footer }: { title: string; children: React.ReactNode; footer: React.ReactNode }) {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-grad-mesh px-4 py-10">
      <div className="mb-8"><Logo large /></div>
      <div className="panel-accent animate-pop-in w-full max-w-sm p-6">
        <h1 className="mb-5 text-xl font-bold tracking-tight">{title}</h1>
        {children}
      </div>
      <p className="mt-5 text-sm text-muted">{footer}</p>
    </div>
  );
}
