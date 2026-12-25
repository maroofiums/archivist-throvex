import { useEffect, useState } from 'react';
import { Outlet } from 'react-router-dom';
import { NavLink, Link, useLocation } from 'react-router-dom';
import {
  BrainCircuit,
  CalendarClock,
  FileText,
  GitCommitHorizontal,
  Menu,
  Search,
  ShieldAlert,
  Sparkles,
  Upload,
  Users,
  X,
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Sheet, SheetContent, SheetTrigger, SheetTitle } from '@/components/ui/sheet';
import { Orb } from '@/components/Orb';
import { cn } from '@/lib/utils';

const nav = [
  { to: '/portal', label: 'Portal', icon: Sparkles },
  { to: '/archivist', label: 'Archivist', icon: BrainCircuit },
  { to: '/documents', label: 'Documents', icon: FileText },
  { to: '/decisions', label: 'Decisions', icon: GitCommitHorizontal },
  { to: '/timeline', label: 'Timeline', icon: CalendarClock },
  { to: '/people', label: 'People', icon: Users },
  { to: '/knowledge-risk', label: 'Knowledge Risk', icon: ShieldAlert },
  { to: '/admin/ingest', label: 'Admin', icon: Upload },
];

function SidebarNav({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <nav className="flex flex-col gap-1" aria-label="Main navigation">
      {nav.map(({ to, label, icon: Icon }) => (
        <NavLink
          key={to}
          to={to}
          onClick={onNavigate}
          className={({ isActive }) =>
            cn(
              'flex items-center gap-3 rounded-2xl px-3.5 py-2.5 text-sm font-medium transition-colors',
              'hover:bg-foreground/5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
              isActive ? 'bg-foreground/8 text-foreground shadow-glass' : 'text-muted-foreground hover:text-foreground'
            )
          }
        >
          <Icon style={{ width: 17, height: 17 }} className="shrink-0" />
          {label}
        </NavLink>
      ))}
    </nav>
  );
}

function ModeBadge() {
  return (
    <div className="flex items-center gap-2 rounded-full bg-foreground/5 px-3 py-1.5 text-[11px] font-medium text-muted-foreground w-fit">
      <span
        className="h-1.5 w-1.5 rounded-full bg-emerald-500"
        aria-hidden="true"
      />
      Connected to backend
    </div>
  );
}

function SidebarInner({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <div className="flex flex-col h-full gap-6 p-4">
      <Link to="/" className="flex items-center gap-3 px-2 pt-2" onClick={onNavigate}>
        <Orb size={38} />
        <div className="leading-tight">
          <p className="font-bold text-[15px] tracking-tight">Vantora Logistics</p>
          <p className="text-[11px] text-muted-foreground">Internal Portal · The Archivist</p>
        </div>
      </Link>
      <SidebarNav onNavigate={onNavigate} />
      <div className="mt-auto flex flex-col gap-3 px-2 pb-2">
        <ModeBadge />
        <div className="flex items-center gap-3">
          <div className="grid place-items-center h-9 w-9 rounded-full bg-gradient-to-br from-primary/70 to-accent/60 text-primary-foreground text-xs font-bold shrink-0">
            AR
          </div>
          <div className="min-w-0 leading-tight">
            <p className="text-[13px] font-semibold truncate">Ayaan Raza</p>
            <p className="text-[11px] text-muted-foreground truncate">Procurement Analyst</p>
          </div>
        </div>
      </div>
    </div>
  );
}

export function AppLayout() {
  const [open, setOpen] = useState(false);
  const location = useLocation();

  useEffect(() => {
    setOpen(false);
  }, [location.pathname]);

  return (
    <div className="min-h-screen">
      <div className="mesh-bg" aria-hidden="true" />

      {/* Floating sidebar (desktop) */}
      <aside className="fixed left-4 top-4 bottom-4 z-40 hidden lg:block w-[240px] rounded-3xl glass shadow-glass-lg">
        <SidebarInner />
      </aside>

      {/* Mobile drawer */}
      <Sheet open={open} onOpenChange={setOpen}>
        <SheetTrigger asChild>
          <Button
            variant="outline"
            size="icon"
            className="fixed left-4 top-4 z-40 lg:hidden rounded-xl glass-strong"
            aria-label="Open navigation menu"
          >
            <Menu style={{ width: 18, height: 18 }} />
          </Button>
        </SheetTrigger>
        <SheetContent side="left" className="p-0 w-[280px] bg-transparent border-0">
          <SheetTitle className="sr-only">Navigation</SheetTitle>
          <div className="m-3 rounded-3xl glass-strong shadow-glass-lg h-[calc(100%-1.5rem)]">
            <SidebarInner onNavigate={() => setOpen(false)} />
          </div>
        </SheetContent>
      </Sheet>

      <div className="lg:pl-[272px]">
        {/* Top bar */}
        <header className="sticky top-0 z-30 px-4 pt-4 pb-2 sm:px-6">
          <div className="rounded-2xl glass-strong shadow-glass flex items-center gap-3 px-4 py-2.5">
            <Link to="/" className="lg:hidden font-bold text-sm tracking-tight pr-1">Vantora</Link>
            <div className="relative flex-1 max-w-md">
              <Search
                style={{ width: 15, height: 15 }}
                className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground"
                aria-hidden="true"
              />
              <Input
                placeholder="Search the company archive..."
                className="pl-9 rounded-xl border-border/60 bg-background/60 h-9 text-[13px]"
                aria-label="Global search"
                onKeyDown={(e) => {
                  if (e.key === 'Enter') {
                    const q = (e.target as HTMLInputElement).value;
                    window.location.href = `/documents?query=${encodeURIComponent(q)}`;
                  }
                }}
              />
            </div>
            <Button asChild className="rounded-xl h-9 text-[13px] hidden sm:inline-flex" size="sm">
              <Link to="/admin/ingest">
                <Upload style={{ width: 15, height: 15 }} className="mr-1.5" />
                Upload
              </Link>
            </Button>
            <div className="flex items-center gap-2.5 sm:pl-2 sm:border-l border-border/60">
              <div className="grid place-items-center h-8 w-8 rounded-full bg-gradient-to-br from-primary/70 to-accent/60 text-primary-foreground text-[11px] font-bold">
                AR
              </div>
              <div className="hidden sm:block leading-tight">
                <p className="text-[12px] font-semibold">Ayaan Raza</p>
                <p className="text-[10px] text-muted-foreground">Procurement</p>
              </div>
            </div>
          </div>
        </header>

        <main className="px-4 sm:px-6 pb-16 pt-4 max-w-[1400px] mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
