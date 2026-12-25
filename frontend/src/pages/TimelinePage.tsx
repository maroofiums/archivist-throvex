import { useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { motion } from 'framer-motion';
import {
  ArrowUpRight,
  Building2,
  CalendarClock,
  FileText,
  GitCommitHorizontal,
  UserPlus,
  UserMinus,
  Users,
} from 'lucide-react';
import { api } from '@/lib/api';
import { TimelineEvent } from '@/types';
import { GlassCard } from '@/components/GlassCard';
import { CitationLinkChip } from '@/components/CitationChip';
import { Skeleton } from '@/components/ui/skeleton';
import { cn } from '@/lib/utils';

const categoryMeta: Record<
  TimelineEvent['category'],
  { label: string; icon: typeof Building2; dot: string; chip: string }
> = {
  milestone: { label: 'Milestone', icon: Building2, dot: 'bg-sky-500', chip: 'bg-sky-500/10 text-sky-700 dark:text-sky-300' },
  hire: { label: 'Hire', icon: UserPlus, dot: 'bg-emerald-500', chip: 'bg-emerald-500/10 text-emerald-700 dark:text-emerald-300' },
  departure: { label: 'Departure', icon: UserMinus, dot: 'bg-rose-500', chip: 'bg-rose-500/10 text-rose-700 dark:text-rose-300' },
  decision: { label: 'Decision', icon: GitCommitHorizontal, dot: 'bg-violet-500', chip: 'bg-violet-500/10 text-violet-700 dark:text-violet-300' },
  growth: { label: 'Growth', icon: Users, dot: 'bg-amber-500', chip: 'bg-amber-500/10 text-amber-700 dark:text-amber-300' },
};

const years = [2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026];

export default function TimelinePage() {
  const { data, isLoading, isError } = useQuery({ queryKey: ['timeline'], queryFn: api.getTimeline });
  const [filter, setFilter] = useState<'all' | TimelineEvent['category']>('all');

  const events = useMemo(() => {
    let list = data ?? [];
    if (filter !== 'all') list = list.filter((e) => e.category === filter);
    return [...list].sort((a, b) => a.date.localeCompare(b.date));
  }, [data, filter]);

  return (
    <div className="max-w-4xl mx-auto">
      <header className="pt-8 pb-6">
        <p className="text-[12px] font-bold uppercase tracking-[0.25em] text-primary mb-2 flex items-center gap-2">
          <CalendarClock style={{ width: 14, height: 14 }} />
          The Vantora Chronicle
        </p>
        <h1 className="font-serif text-4xl font-medium tracking-tight">2019 – 2026, one line at a time.</h1>
        <p className="text-muted-foreground mt-2 text-[15px] max-w-2xl leading-relaxed">
          Every milestone, hire, departure and major decision — each linked to the documents that record it.
        </p>
      </header>

      <div className="flex flex-wrap gap-2 mb-8" role="tablist" aria-label="Filter events">
        {(['all', 'milestone', 'hire', 'departure', 'decision', 'growth'] as const).map((f) => (
          <button
            key={f}
            role="tab"
            aria-selected={filter === f}
            onClick={() => setFilter(f)}
            className={cn(
              'rounded-full px-3.5 py-1.5 text-[12.5px] font-semibold capitalize transition-colors',
              filter === f
                ? 'bg-foreground text-background'
                : 'glass shadow-glass hover:bg-foreground/5 text-muted-foreground'
            )}
          >
            {f === 'all' ? 'All events' : `${f}s`}
          </button>
        ))}
      </div>

      {isLoading && (
        <div className="space-y-4">
          {Array.from({ length: 6 }).map((_, i) => (
            <Skeleton key={i} className="h-28 rounded-2xl" />
          ))}
        </div>
      )}
      {isError && (
        <GlassCard className="p-6 text-[14px] text-destructive">
          Could not load the timeline. Please try again.
        </GlassCard>
      )}

      <div className="relative pl-6 sm:pl-8">
        <div className="absolute left-[7px] sm:left-[11px] top-2 bottom-2 w-px bg-border" aria-hidden="true" />
        <div className="space-y-5">
          {events.map((e, i) => {
            const meta = categoryMeta[e.category];
            const Icon = meta.icon;
            return (
              <motion.div
                key={e.id}
                initial={{ opacity: 0, y: 16 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true, margin: '-40px' }}
                transition={{ duration: 0.45, delay: Math.min(i * 0.03, 0.3) }}
                className="relative"
              >
                <span
                  className={cn(
                    'absolute -left-6 sm:-left-8 top-6 grid place-items-center h-4 w-4 rounded-full ring-4 ring-background',
                    meta.dot
                  )}
                  aria-hidden="true"
                >
                  <Icon style={{ width: 9, height: 9 }} className="text-white" />
                </span>
                <GlassCard className="p-5">
                  <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5 mb-2">
                    <span className="text-[12px] font-bold text-muted-foreground tabular-nums">{e.date}</span>
                    <span className={cn('rounded-full px-2 py-0.5 text-[11px] font-semibold', meta.chip)}>
                      {meta.label}
                    </span>
                    <span className="text-[11px] text-muted-foreground ml-auto">{e.year}</span>
                  </div>
                  <h2 className="font-semibold text-[15.5px] leading-snug">{e.title}</h2>
                  <p className="text-[13.5px] text-muted-foreground leading-relaxed mt-1.5">{e.description}</p>
                  {e.document_ids.length > 0 && (
                    <div className="flex flex-wrap gap-2 mt-3">
                      {e.document_ids.map((id) => (
                        <CitationLinkChip key={id} docId={id} label="Source document" />
                      ))}
                    </div>
                  )}
                </GlassCard>
              </motion.div>
            );
          })}
        </div>
        {events.length === 0 && !isLoading && (
          <GlassCard className="p-8 text-center text-[14px] text-muted-foreground">
            No events for this filter.
          </GlassCard>
        )}
      </div>

      <p className="text-[12px] text-muted-foreground flex items-center gap-1.5 mt-8 justify-center">
        <FileText style={{ width: 12, height: 12 }} />
        Source chips open the linked document in the library.
        <ArrowUpRight style={{ width: 11, height: 11 }} />
      </p>
    </div>
  );
}
