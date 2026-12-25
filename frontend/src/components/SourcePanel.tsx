import { X } from 'lucide-react';
import { Citation, DocumentMeta } from '@/types';
import { DocTypeBadge, docTypeLabel } from '@/components/DocTypeBadge';
import { GlassCard } from '@/components/GlassCard';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

interface SourcePanelProps {
  citation: Citation | null;
  document?: DocumentMeta;
  onClose: () => void;
  className?: string;
}

/** Highlight the snippet's sentences inside the full document body. */
function HighlightedBody({ body, snippet }: { body: string; snippet: string }) {
  const keyPhrases = snippet
    .split(/[.\n]/)
    .map((s) => s.trim())
    .filter((s) => s.length > 30);
  // Mark sentences of the body that also appear (partially) in the snippet
  const sentences = body.split(/(?<=[.\n])(?=[A-Z0-9])/);
  const snippetNorm = snippet.toLowerCase();
  return (
    <p className="text-[13.5px] leading-[1.8] whitespace-pre-wrap">
      {sentences.map((s, i) => {
        const n = s.toLowerCase().replace(/\s+/g, ' ');
        const frag = keyPhrases.find((p) => {
          const pn = p.toLowerCase().replace(/\s+/g, ' ').slice(0, 45);
          return pn.length > 15 && n.includes(pn);
        });
        return (
          <span key={i} className={cn(frag && 'bg-amber-200/70 dark:bg-amber-400/25 rounded-sm')}>
            {s}
          </span>
        );
      })}
    </p>
  );
}

export function SourcePanel({ citation, document, onClose, className }: SourcePanelProps) {
  if (!citation) return null;
  return (
    <GlassCard strong className={cn('h-full flex flex-col overflow-hidden', className)}>
      <div className="flex items-start justify-between gap-3 p-5 border-b border-border/60">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-widest text-muted-foreground mb-1">
            Source {citation.id} · relevance {(citation.score * 100).toFixed(0)}%
          </p>
          <h3 className="font-semibold leading-snug text-balance">{citation.title}</h3>
        </div>
        <Button variant="ghost" size="icon" onClick={onClose} aria-label="Close source panel" className="shrink-0">
          <X style={{ width: 16, height: 16 }} />
        </Button>
      </div>
      <div className="p-5 border-b border-border/60 grid grid-cols-2 gap-x-4 gap-y-3 text-[13px]">
        <div>
          <p className="text-muted-foreground text-[11px] mb-0.5">Type</p>
          <DocTypeBadge type={citation.doc_type} />
        </div>
        <div>
          <p className="text-muted-foreground text-[11px] mb-0.5">Date</p>
          <p className="font-medium">{citation.date}</p>
        </div>
        <div>
          <p className="text-muted-foreground text-[11px] mb-0.5">Author</p>
          <p className="font-medium">{citation.author}</p>
        </div>
        <div>
          <p className="text-muted-foreground text-[11px] mb-0.5">Department</p>
          <p className="font-medium">{citation.department}</p>
        </div>
      </div>
      {citation.snippet && (
        <div className="p-5 border-b border-border/60 bg-amber-50/50 dark:bg-amber-500/5">
          <p className="text-[11px] font-semibold uppercase tracking-widest text-muted-foreground mb-2">
            Supporting passage {citation.page ? `· page ${citation.page}` : ''}
          </p>
          <p className="text-[13.5px] leading-relaxed">{citation.snippet}</p>
        </div>
      )}
      <div className="p-5 overflow-auto flex-1 min-h-0">
        {document ? (
          <>
            <p className="text-[11px] font-semibold uppercase tracking-widest text-muted-foreground mb-2">
              Full document — {docTypeLabel(document.doc_type)}
            </p>
            <HighlightedBody body={document.body} snippet={citation.snippet} />
          </>
        ) : (
          <div className="space-y-2" aria-hidden="true">
            {Array.from({ length: 6 }).map((_, i) => (
              <div key={i} className="h-3.5 rounded bg-muted animate-pulse" style={{ width: `${92 - (i % 3) * 18}%` }} />
            ))}
          </div>
        )}
      </div>
    </GlassCard>
  );
}
