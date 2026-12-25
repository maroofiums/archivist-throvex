import { useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { motion } from 'framer-motion';
import { CheckCircle2, CircleDashed, GitCommitHorizontal, Search, Undo2 } from 'lucide-react';
import { api } from '@/lib/api';
import { Decision } from '@/types';
import { GlassCard } from '@/components/GlassCard';
import { CitationLinkChip } from '@/components/CitationChip';
import { Skeleton } from '@/components/ui/skeleton';
import { Input } from '@/components/ui/input';
import { cn } from '@/lib/utils';

const statusMeta: Record<Decision['status'], { label: string; cls: string; icon: typeof CheckCircle2 }> = {
  active: { label: 'Active', cls: 'bg-emerald-500/10 text-emerald-700 dark:text-emerald-300', icon: CheckCircle2 },
  under_review: { label: 'Under review', cls: 'bg-amber-500/10 text-amber-700 dark:text-amber-300', icon: CircleDashed },
  superseded: { label: 'Superseded', cls: 'bg-slate-500/10 text-slate-700 dark:text-slate-300', icon: Undo2 },
  closed: { label: 'Closed', cls: 'bg-sky-500/10 text-sky-700 dark:text-sky-300', icon: CheckCircle2 },
};

export default function DecisionsPage() {
  const { data, isLoading, isError } = useQuery({ queryKey: ['decisions'], queryFn: api.getDecisions });
  const [query, setQuery] = useState('');
  const [expanded, setExpanded] = useState<string | null>(null);

  const featured = useMemo(() => (data ?? []).find((d) => d.featured), [data]);
  const rest = useMemo(() => {
    let list = (data ?? []).filter((d) => !d.featured);
    if (query.trim()) {
      const q = query.toLowerCase();
      list = list.filter(
        (d) =>
          d.title.toLowerCase().includes(q) ||
          d.summary.toLowerCase().includes(q) ||
          d.owner.toLowerCase().includes(q)
      );
    }
    return [...list].sort((a, b) => b.date.localeCompare(a.date));
  }, [data, query]);

  const DecisionCard = ({ d, large }: { d: Decision; large?: boolean }) => {
    const st = statusMeta[d.status];
    const isOpen = expanded === d.id;
    return (
      <motion.div
        initial={{ opacity: 0, y: 16 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.45 }}
        className={cn(large && 'sm:col-span-2')}
      >
        <GlassCard
          className={cn(
            'p-6 h-full transition-shadow hover:shadow-glass-lg',
            d.featured && 'ring-1 ring-primary/30'
          )}
        >
          <div className="flex flex-wrap items-center gap-2 mb-3">
            <span className={cn('inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11px] font-semibold', st.cls)}>
              <st.icon style={{ width: 12, height: 12 }} />
              {st.label}
            </span>
            <span className="text-[12px] text-muted-foreground font-medium">{d.date}</span>
            {d.featured && (
              <span className="ml-auto rounded-full bg-primary/10 text-primary px-2.5 py-0.5 text-[11px] font-bold">
                Featured
              </span>
            )}
          </div>
          <h2 className={cn('font-semibold leading-snug text-balance', large ? 'text-xl' : 'text-[16px]')}>
            {d.title}
          </h2>
          <p className="text-[13.5px] text-muted-foreground leading-relaxed mt-2">{d.summary}</p>

          <dl className="grid grid-cols-2 gap-3 mt-4 text-[13px]">
            <div>
              <dt className="text-[11px] uppercase tracking-widest text-muted-foreground">Owner</dt>
              <dd className="font-medium mt-0.5">{d.owner}</dd>
            </div>
            <div>
              <dt className="text-[11px] uppercase tracking-widest text-muted-foreground">Department</dt>
              <dd className="font-medium mt-0.5">{d.department}</dd>
            </div>
          </dl>

          <button
            onClick={() => setExpanded(isOpen ? null : d.id)}
            aria-expanded={isOpen}
            className="mt-4 text-[13px] font-semibold text-primary hover:underline underline-offset-4 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring rounded"
          >
            {isOpen ? 'Hide reasoning' : 'Show reasoning & sources'}
          </button>

          {isOpen && (
            <motion.div
              initial={{ opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: 'auto' }}
              className="overflow-hidden"
            >
              <div className="mt-4 rounded-xl bg-foreground/[0.04] p-4">
                <p className="text-[11px] font-semibold uppercase tracking-widest text-muted-foreground mb-2">
                  Reasoning
                </p>
                <p className="text-[13.5px] leading-relaxed">{d.reasoning}</p>
              </div>
              <div className="mt-3">
                <p className="text-[11px] font-semibold uppercase tracking-widest text-muted-foreground mb-2">
                  Linked sources
                </p>
                <div className="flex flex-wrap gap-2">
                  {d.source_doc_ids.map((id) => (
                    <CitationLinkChip key={id} docId={id} label="Source document" />
                  ))}
                </div>
              </div>
            </motion.div>
          )}
        </GlassCard>
      </motion.div>
    );
  };

  return (
    <div className="max-w-5xl mx-auto">
      <header className="pt-8 pb-6">
        <p className="text-[12px] font-bold uppercase tracking-[0.25em] text-primary mb-2 flex items-center gap-2">
          <GitCommitHorizontal style={{ width: 14, height: 14 }} />
          Decision Ledger
        </p>
        <h1 className="font-serif text-4xl font-medium tracking-tight">What was decided, and why.</h1>
        <p className="text-muted-foreground mt-2 text-[15px] max-w-2xl leading-relaxed">
          Every major decision with its owner, reasoning summary and the sources behind it.
        </p>
      </header>

      <div className="relative mb-8 max-w-sm">
        <Search style={{ width: 15, height: 15 }} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground" />
        <Input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search decisions..."
          className="pl-9 rounded-xl"
          aria-label="Search decisions"
        />
      </div>

      {isLoading && (
        <div className="grid sm:grid-cols-2 gap-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-56 rounded-2xl" />
          ))}
        </div>
      )}
      {isError && (
        <GlassCard className="p-6 text-[14px] text-destructive">Could not load decisions. Please try again.</GlassCard>
      )}

      {featured && (
        <div className="grid sm:grid-cols-2 gap-4 mb-6">
          <DecisionCard d={featured} large />
        </div>
      )}

      <div className="grid sm:grid-cols-2 gap-4">
        {rest.map((d) => (
          <DecisionCard key={d.id} d={d} />
        ))}
      </div>

      {!isLoading && rest.length === 0 && !isError && (
        <GlassCard className="p-8 text-center text-[14px] text-muted-foreground">
          No decisions match “{query}”.
        </GlassCard>
      )}
    </div>
  );
}
