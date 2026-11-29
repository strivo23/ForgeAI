import { NavLink } from "react-router-dom";
import {
  LayoutDashboard,
  Sparkles,
  Database,
  Library,
  FlaskConical,
  Gauge,
  FileBarChart,
  Settings,
  Hammer,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";

interface NavItem {
  label: string;
  to: string;
  icon: LucideIcon;
}

const workspace: NavItem[] = [
  { label: "Overview", to: "/", icon: LayoutDashboard },
  { label: "Create Agent", to: "/create", icon: Sparkles },
  { label: "Knowledge Base", to: "/knowledge", icon: Database },
  { label: "Agent Library", to: "/agents", icon: Library },
];

const operations: NavItem[] = [
  { label: "Evaluations", to: "/evaluations", icon: FlaskConical },
  { label: "Optimization", to: "/optimization", icon: Gauge },
  { label: "Reports", to: "/reports", icon: FileBarChart },
];

const system: NavItem[] = [
  { label: "Settings", to: "/settings", icon: Settings },
];

function NavSection({ title, items }: { title: string; items: NavItem[] }) {
  return (
    <div className="mb-5">
      <p className="hidden px-3 mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-muted lg:block">
        {title}
      </p>
      <ul className="space-y-0.5">
        {items.map((item) => {
          const Icon = item.icon;
          return (
            <li key={item.to}>
              <NavLink
                to={item.to}
                end={item.to === "/"}
                className={({ isActive }) =>
                  [
                    "flex items-center justify-center gap-2.5 rounded-md px-2 py-2 text-sm transition-colors lg:justify-start lg:px-3",
                    isActive
                      ? "bg-primary/10 text-primary font-medium"
                      : "text-ink/70 hover:bg-ink/[0.04] hover:text-ink",
                  ].join(" ")
                }
              >
                <Icon size={17} strokeWidth={2} />
                <span className="hidden lg:inline">{item.label}</span>
              </NavLink>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

export default function Sidebar() {
  return (
    <aside className="flex w-14 shrink-0 flex-col border-r border-line bg-surface md:w-16 lg:w-60">
      <div className="flex h-14 items-center justify-center gap-2 border-b border-line px-2 lg:justify-start lg:px-4">
        <div className="flex h-7 w-7 items-center justify-center rounded-md bg-primary text-white">
          <Hammer size={16} />
        </div>
        <span className="hidden text-[15px] font-semibold tracking-tight text-ink lg:inline">
          ForgeAI
        </span>
      </div>

      <nav className="flex-1 overflow-y-auto px-2 py-4">
        <NavSection title="Workspace" items={workspace} />
        <NavSection title="Operations" items={operations} />
        <NavSection title="System" items={system} />
      </nav>

      <div className="hidden border-t border-line p-3 text-[11px] text-muted lg:block">
        v0.1.0 · development
      </div>
    </aside>
  );
}
