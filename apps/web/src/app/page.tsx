import { Dashboard } from "@/components/dashboard/dashboard";

export default function Home() {
  return (
    <div className="space-y-6 animate-fade-in">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Dashboard</h1>
          <p className="text-muted-foreground">
            Transform chaos into intelligence — continuously
          </p>
        </div>
      </div>
      <Dashboard />
    </div>
  );
}
