import { useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { motion } from 'framer-motion';
import { FileText, LayoutGrid, List, Search, X } from 'lucide-react';
import { api } from '@/lib/api';
import { DocumentMeta } from '@/types';
import { GlassCard } from '@/components/GlassCard';
import { DocTypeBadge, docTypeLabel } from '@/components/DocTypeBadge';
import { Skeleton } from '@/components/ui/skeleton';
import { Input } from '@/components/ui/input';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

const types = ['all', 'email', 'meeting', 'policy', 'contract', 'report', 'handover', 'incident', 'weekly_update', 'vendor_memo', 'customer_feedback'];
const yearsList = ['all', 2021, 2022, 2023, 2024, 2025, 2026];

function DocumentRow({ d, onOpen }: { d: DocumentMeta; onOpen: (d: DocumentMeta) => void }) {
  return (
    <button
      onClick={() => onOpen(d)}
      className="w-full text-left grid grid-cols-[1fr_auto] sm:grid-cols-[1.6fr_0.7fr_0.7fr_auto] gap-x-4 items-center px-4 py-3 rounded-xl hover:bg-foreground/5 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
    >
      <div className="min-w-0">
        <p className="text-[13.5px] font-medium truncate">{d.title}</p>
        <p className="text-[11.5px] text-muted-foreground truncate sm:hidden">
          {docTypeLabel(d.doc_type)} · {d.author}
        </p>
      </div>
      <span className="hidden sm:block text-[12px] text-muted-foreground truncate">{d.author}</span>
      <span className="hidden sm:block text-[12px] text-muted-foreground tabular-nums">{d.date}</span>
      <DocTypeBadge type={d.doc_type} />
    </button>
  );
}

function DocumentCard({ d, onOpen, index }: { d: DocumentMeta; onOpen: (d: DocumentMeta) => void; index: number }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: Math.min(index * 0.03, 0.25), duration: 0.4 }}
    >
      <button
        onClick={() => onOpen(d)}
        className="text-left w-full h-full rounded-2xl glass shadow-glass p-5 hover:shadow-glass-lg transition-shadow focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      >
        <div className="flex items-center justify-between gap-2 mb-2.5">
          <DocTypeBadge type={d.doc_type} />
          <span className="text-[11px] text-muted-foreground tabular-nums">{d.date}</span>
        </div>
        <p className="text-[14px] font-semibold leading-snug line-clamp-2 text-balance">{d.title}</p>
        <p className="text-[12.5px] text-muted-foreground line-clamp-3 mt-2 leading-relaxed">
          {d.body.replace(/\n+/g, ' ').slice(0, 160)}…
        </p>
        <p className="text-[11.5px] text-muted-foreground mt-3">
          {d.author} · {d.department}
        </p>
      </button>
    </motion.div>
  );
}

function DocumentDrawer({
  doc,
  onClose,
}: {
  doc: DocumentMeta | null;
  onClose: () => void;
}) {
  if (!doc) return null;
  return (
    <div className="fixed inset-0 z-50" role="dialog" aria-modal="true" aria-label={`Document: ${doc.title}`}>
      <div className="absolute inset-0 bg-background/60 backdrop-blur-sm" onClick={onClose} />
      <motion.aside
        initial={{ x: '100%' }}
        animate={{ x: 0 }}
        transition={{ type: 'spring', damping: 30, stiffness: 300 }}
        className="absolute right-3 top-3 bottom-3 w-[min(560px,calc(100%-1.5rem))]"
      >
        <GlassCard strong className="h-full flex flex-col overflow-hidden">
          <div className="flex items-start justify-between gap-3 p-6 border-b border-border/60">
            <div>
              <div className="flex items-center gap-2 mb-2">
                <DocTypeBadge type={doc.doc_type} />
                <span className="text-[12px] text-muted-foreground tabular-nums">{doc.date}</span>
              </div>
              <h2 className="font-semibold text-lg leading-snug text-balance">{doc.title}</h2>
            </div>
            <Button variant="ghost" size="icon" onClick={onClose} aria-label="Close document">
              <X style={{ width: 16, height: 16 }} />
            </Button>
          </div>
          <div className="p-6 grid grid-cols-3 gap-4 text-[13px] border-b border-border/60">
            <div>
              <p className="text-[11px] uppercase tracking-widest text-muted-foreground">Author</p>
              <p className="font-medium mt-0.5">{doc.author}</p>
            </div>
            <div>
              <p className="text-[11px] uppercase tracking-widest text-muted-foreground">Department</p>
              <p className="font-medium mt-0.5">{doc.department}</p>
            </div>
            <div>
              <p className="text-[11px] uppercase tracking-widest text-muted-foreground">Year</p>
              <p className="font-medium mt-0.5">{doc.year}</p>
            </div>
          </div>
          <div className="p-6 overflow-auto flex-1">
            <pre className="whitespace-pre-wrap font-sans text-[13.5px] leading-[1.8]">{doc.body}</pre>
          </div>
          <div className="p-4 border-t border-border/60 flex justify-between items-center text-[12px] text-muted-foreground">
            <span className="flex items-center gap-1.5">
              <FileText style={{ width: 12, height: 12 }} />
              Indexed by the Archivist
            </span>
            <Link to="/archivist" className="text-primary font-semibold hover:underline underline-offset-2">
              Ask about this document
            </Link>
          </div>
        </GlassCard>
      </motion.aside>
    </div>
  );
}

export default function DocumentsPage() {
  const [params, setParams] = useSearchParams();
  const [query, setQuery] = useState(params.get('query') ?? '');
  const [type, setType] = useState('all');
  const [year, setYear] = useState('all');
  const [view, setView] = useState<'table' | 'cards'>('table');
  const [openDoc, setOpenDoc] = useState<DocumentMeta | null>(null);
  const [inputValue, setInputValue] = useState(params.get('query') ?? '');

  const { data, isLoading, isError } = useQuery({
    queryKey: ['documents', query, type, year],
    queryFn: () => api.getDocuments({ query, type, year }),
  });

  const authors = useMemo(
    () => ['all', ...Array.from(new Set((data?.items ?? []).map((d) => d.author)))],
    [data]
  );

  const activeFilters = [
    type !== 'all' && { label: `Type: ${docTypeLabel(type)}`, clear: () => setType('all') },
    year !== 'all' && { label: `Year: ${year}`, clear: () => setYear('all') },
    query && { label: `“${query}”`, clear: () => { setQuery(''); setInputValue(''); setParams({}); } },
  ].filter(Boolean) as { label: string; clear: () => void }[];

  return (
    <div className="max-w-5xl mx-auto">
      <header className="pt-8 pb-6">
        <p className="text-[12px] font-bold uppercase tracking-[0.25em] text-primary mb-2 flex items-center gap-2">
          <FileText style={{ width: 14, height: 14 }} />
          Document Library
        </p>
        <h1 className="font-serif text-4xl font-medium tracking-tight">The company record.</h1>
        <p className="text-muted-foreground mt-2 text-[15px] max-w-2xl leading-relaxed">
          Every document in the archive, searchable by title, content and author.
        </p>
      </header>

      <GlassCard className="p-4 mb-6 flex flex-col lg:flex-row gap-3">
        <form
          className="relative flex-1"
          onSubmit={(e) => {
            e.preventDefault();
            setQuery(inputValue);
          }}
        >
          <Search style={{ width: 15, height: 15 }} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground" />
          <Input
            value={inputValue}
            onChange={(e) => setInputValue(e.target.value)}
            placeholder="Search titles, content, authors..."
            className="pl-9 rounded-xl"
            aria-label="Search documents"
          />
        </form>
        <div className="flex gap-2 overflow-x-auto no-scrollbar">
          <select
            value={type}
            onChange={(e) => setType(e.target.value)}
            aria-label="Filter by type"
            className="rounded-xl border border-border/70 bg-background/70 px-3 py-2 text-[13px] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            {types.map((t) => (
              <option key={t} value={t}>{t === 'all' ? 'All types' : docTypeLabel(t)}</option>
            ))}
          </select>
          <select
            value={year}
            onChange={(e) => setYear(e.target.value)}
            aria-label="Filter by year"
            className="rounded-xl border border-border/70 bg-background/70 px-3 py-2 text-[13px] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            {yearsList.map((y) => (
              <option key={y} value={y}>{y === 'all' ? 'All years' : y}</option>
            ))}
          </select>
          <div className="flex rounded-xl border border-border/70 overflow-hidden shrink-0" role="group" aria-label="View mode">
            <button
              onClick={() => setView('table')}
              className={cn('px-2.5 grid place-items-center', view === 'table' ? 'bg-foreground text-background' : 'hover:bg-foreground/5')}
              aria-label="Table view"
              aria-pressed={view === 'table'}
            >
              <List style={{ width: 15, height: 15 }} />
            </button>
            <button
              onClick={() => setView('cards')}
              className={cn('px-2.5 grid place-items-center', view === 'cards' ? 'bg-foreground text-background' : 'hover:bg-foreground/5')}
              aria-label="Card view"
              aria-pressed={view === 'cards'}
            >
              <LayoutGrid style={{ width: 15, height: 15 }} />
            </button>
          </div>
        </div>
      </GlassCard>

      {activeFilters.length > 0 && (
        <div className="flex flex-wrap gap-2 mb-4">
          {activeFilters.map((f) => (
            <button
              key={f.label}
              onClick={f.clear}
              className="inline-flex items-center gap-1.5 rounded-full bg-primary/10 text-primary px-3 py-1 text-[12px] font-semibold hover:bg-primary/20 transition-colors"
            >
              {f.label}
              <X style={{ width: 11, height: 11 }} />
            </button>
          ))}
        </div>
      )}

      {isLoading && (
        <div className="space-y-2">
          {Array.from({ length: 8 }).map((_, i) => (
            <Skeleton key={i} className="h-14 rounded-xl" />
          ))}
        </div>
      )}
      {isError && (
        <GlassCard className="p-6 text-[14px] text-destructive">Could not load documents. Please try again.</GlassCard>
      )}

      {!isLoading && !isError && (
        <>
          <p className="text-[12px] text-muted-foreground mb-3">
            {data?.total ?? 0} document{(data?.total ?? 0) === 1 ? '' : 's'} found
          </p>
          {view === 'table' ? (
            <GlassCard className="p-2">
              <div className="hidden sm:grid grid-cols-[1.6fr_0.7fr_0.7fr_auto] gap-x-4 px-4 py-2 text-[11px] font-semibold uppercase tracking-widest text-muted-foreground">
                <span>Title</span>
                <span>Author</span>
                <span>Date</span>
                <span>Type</span>
              </div>
              <div className="space-y-0.5">
                {(data?.items ?? []).map((d) => (
                  <DocumentRow key={d.id} d={d} onOpen={setOpenDoc} />
                ))}
              </div>
            </GlassCard>
          ) : (
            <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
              {(data?.items ?? []).map((d, i) => (
                <DocumentCard key={d.id} d={d} onOpen={setOpenDoc} index={i} />
              ))}
            </div>
          )}
          {(data?.total ?? 0) === 0 && (
            <GlassCard className="p-10 text-center">
              <p className="text-[14px] font-medium">No documents found.</p>
              <p className="text-[13px] text-muted-foreground mt-1">Try a different search or clear the filters.</p>
            </GlassCard>
          )}
        </>
      )}

      <DocumentDrawer doc={openDoc} onClose={() => setOpenDoc(null)} />
    </div>
  );
}
