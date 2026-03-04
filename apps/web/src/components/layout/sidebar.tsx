"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";
import {
  LayoutDashboard,
  Upload,
  Search,
  Network,
  RefreshCw,
  Settings,
  Plug,
  AlertTriangle,
} from "lucide-react";

const routes = [
  {
    label: "Overview",
    icon: LayoutDashboard,
    href: "/",
  },
  {
    label: "Ingestion",
    icon: Upload,
    href: "/ingestion",
  },
  {
    label: "Query Lab",
    icon: Search,
    href: "/query",
  },
  {
    label: "Knowledge Graph",
    icon: Network,
    href: "/graph",
  },
  {
    label: "Connectors",
    icon: Plug,
    href: "/connectors",
  },
  {
    label: "Sync Monitor",
    icon: RefreshCw,
    href: "/sync",
  },
  {
    label: "Contradictions",
    icon: AlertTriangle,
    href: "/contradictions",
  },
  {
    label: "Settings",
    icon: Settings,
    href: "/settings",
  },
];

export function Sidebar() {
  const pathname = usePathname();

  return (
    <div className="flex flex-col w-64 h-screen border-r bg-card">
      <div className="flex items-center h-16 px-6 border-b">
        <div className="flex items-center gap-2">
          <div className="w-8 h-8 rounded-lg bg-primary flex items-center justify-center">
            <span className="text-white font-bold text-sm">DEE</span>
          </div>
          <span className="font-bold text-lg">Data Entropy</span>
        </div>
      </div>
      
      <nav className="flex-1 p-4 space-y-1">
        {routes.map((route) => {
          const isActive = pathname === route.href;
          return (
            <Link
              key={route.href}
              href={route.href}
              className={cn(
                "flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition-colors",
                isActive
                  ? "bg-primary text-primary-foreground"
                  : "text-muted-foreground hover:bg-muted hover:text-foreground"
              )}
            >
              <route.icon className="w-5 h-5" />
              {route.label}
            </Link>
          );
        })}
      </nav>

      <div className="p-4 border-t">
        <div className="p-3 rounded-lg bg-muted">
          <p className="text-xs text-muted-foreground">
            <span className="font-medium">Pro Tip:</span> Use MCP Server to integrate with Claude or Cursor
          </p>
        </div>
      </div>
    </div>
  );
}
