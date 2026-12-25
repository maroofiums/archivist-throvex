import { useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { motion } from 'framer-motion';
import { Search, ShieldAlert, Users } from 'lucide-react';
import { api } from '@/lib/api';
import { Person } from '@/types';
import { GlassCard } from '@/components/GlassCard';
import { Skeleton } from '@/components/ui/skeleton';
import { Input } from '@/components/ui/input';
import { Progress } from '@/components/ui/progress';
import { cn } from '@/lib/utils';

function initials(name: string) {
  return name
    .split(' ')
    .map((n) => n[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();
}

function riskTone(score: number) {
  if (score >= 60) return 'bg-rose-500/10 text-rose-700 dark:text-rose-300';
  if (score >= 30) return 'bg-amber-500/10 text-amber-700 dark:text-amber-300';
  return 'bg-emerald-500/10 text-emerald-700 dark:text-emerald-300';
}

function PersonCard({ p, index }: { p: Person; index: number }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: Math.min(index * 0.03, 0.3), duration: 0.4 }}
    >
      <GlassCard className="p-5 h-full hover:shadow-glass-lg transition-shadow">
        <div className="flex items-start gap-3.5">
          <div
            className={cn(
              'grid place-items-center h-11 w-11 rounded-2xl text-[13px] font-bold shrink-0 text-white',
              p.status === 'alumni' ? 'bg-gradient-to-br from-slate-400 to-slate-500' : 'bg-gradient-to-br from-primary/80 to-accent/70'
            )}
          >
            {initials(p.name)}
          </div>
          <div className="min-w-0 flex-1">
            <p className="font-semibold text-[14.5px] truncate">{p.name}</p>
            <p className="text-[12.5px] text-muted-foreground truncate">{p.role}</p>
            <p className="text-[11px] text-muted-foreground mt-0.5">
              {p.department}{p.location ? ` · ${p.location}` : ''}
            </p>
          </div>
          <span className={cn('rounded-full px-2 py-0.5 text-[11px] font-bold shrink-0', riskTone(p.knowledge_risk))}>
            {p.knowledge_risk}%
          </span>
        </div>
        <div className="grid grid-cols-2 gap-2 mt-4 text-[12px]">
          <div className="rounded-lg bg-foreground/[0.04] px-2.5 py-1.5">
            <span className="font-bold">{p.documents_authored}</span>{' '}
            <span className="text-muted-foreground">documents</span>
          </div>
          <div className="rounded-lg bg-foreground/[0.04] px-2.5 py-1.5">
            <span className="font-bold">{p.decisions_owned}</span>{' '}
            <span className="text-muted-foreground">decisions</span>
          </div>
        </div>
        {p.status === 'alumni' && (
          <p className="text-[11.5px] text-muted-foreground mt-3 leading-relaxed">
            Left {p.left} after {p.tenure_years.toFixed(1)} years.
            {p.successor ? ` Succeeded by ${p.successor}.` : ' No successor named.'}
          </p>
        )}
      </GlassCard>
    </motion.div>
  );
}

export default function PeoplePage() {
  const { data, isLoading, isError } = useQuery({ queryKey: ['people'], queryFn: api.getPeople });
  const [query, setQuery] = useState('');
  const [dept, setDept] = useState('all');

  const departments = useMemo(
    () => ['all', ...Array.from(new Set((data ?? []).map((p) => p.department)))],
    [data]
  );

  const filtered = useMemo(() => {
    let list = data ?? [];
    if (query.trim()) {
      const q = query.toLowerCase();
      list = list.filter(
        (p) => p.name.toLowerCase().includes(q) || p.role.toLowerCase().includes(q)
      );
    }
    if (dept !== 'all') list = list.filter((p) => p.department === dept);
    return list;
  }, [data, query, dept]);

  const current = filtered.filter((p) => p.status === 'current');
  const alumni = filtered.filter((p) => p.status === 'alumni');

  return (
    <div className="max-w-5xl mx-auto">
      <header className="pt-8 pb-6">
        <p className="text-[12px] font-bold uppercase tracking-[0.25em] text-primary mb-2 flex items-center gap-2">
          <Users style={{ width: 14, height: 14 }} />
          People
        </p>
        <h1 className="font-serif text-4xl font-medium tracking-tight">Who holds the knowledge.</h1>
        <p className="text-muted-foreground mt-2 text-[15px] max-w-2xl leading-relaxed">
          Each person carries a share of the company's record: the documents they wrote and the decisions they
          owned. The percentage is how much of it is at risk.
        </p>
      </header>

      <div className="flex flex-col sm:flex-row gap-3 mb-8">
        <div className="relative flex-1 max-w-sm">
          <Search style={{ width: 15, height: 15 }} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground" />
          <Input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search people or roles..."
            className="pl-9 rounded-xl"
            aria-label="Search people"
          />
        </div>
        <div className="flex gap-2 flex-wrap">
          {departments.map((d) => (
            <button
              key={d}
              onClick={() => setDept(d)}
              className={cn(
                'rounded-full px-3 py-1.5 text-[12px] font-semibold transition-colors',
                dept === d ? 'bg-foreground text-background' : 'glass shadow-glass hover:bg-foreground/5 text-muted-foreground'
              )}
            >
              {d === 'all' ? 'All departments' : d}
            </button>
          ))}
        </div>
      </div>

      {isLoading && (
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {Array.from({ length: 6 }).map((_, i) => (
            <Skeleton key={i} className="h-44 rounded-2xl" />
          ))}
        </div>
      )}
      {isError && (
        <GlassCard className="p-6 text-[14px] text-destructive">Could not load people. Please try again.</GlassCard>
      )}

      {!isLoading && !isError && (
        <>
          <section aria-label="Current employees" className="mb-10">
            <h2 className="text-[13px] font-bold uppercase tracking-widest text-muted-foreground mb-4">
              Current · {current.length}
            </h2>
            <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
              {current.map((p, i) => (
                <PersonCard key={p.id} p={p} index={i} />
              ))}
            </div>
          </section>

          <section aria-label="Alumni">
            <div className="flex items-center gap-2 mb-4">
              <h2 className="text-[13px] font-bold uppercase tracking-widest text-rose-600 dark:text-rose-400">
                Alumni · {alumni.length}
              </h2>
              <span className="inline-flex items-center gap-1 text-[12px] text-muted-foreground">
                <ShieldAlert style={{ width: 13, height: 13 }} />
                knowledge tied to them remains in the registry
              </span>
            </div>
            {alumni.length === 0 ? (
              <GlassCard className="p-8 text-center text-[14px] text-muted-foreground">No alumni match your filters.</GlassCard>
            ) : (
              <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
                {alumni.map((p, i) => (
                  <PersonCard key={p.id} p={p} index={i} />
                ))}
              </div>
            )}
          </section>

          {current.length === 0 && alumni.length === 0 && (
            <GlassCard className="p-8 text-center text-[14px] text-muted-foreground">
              No people match “{query}”.
            </GlassCard>
          )}
        </>
      )}
    </div>
  );
}
