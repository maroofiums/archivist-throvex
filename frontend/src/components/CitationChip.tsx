import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import { FileText } from 'lucide-react';
import { Citation } from '@/types';
import { docTypeLabel } from '@/components/DocTypeBadge';
import { cn } from '@/lib/utils';

interface CitationChipProps {
  citation: Citation;
  onOpen?: (c: Citation) => void;
  compact?: boolean;
  className?: string;
}

export function CitationChip({ citation, onOpen, compact, className }: CitationChipProps) {
  const inner = (
    <>
      <span className="grid place-items-center h-5 w-5 rounded-md bg-primary/15 text-primary text-[11px] font-bold shrink-0">
        {citation.id}
      </span>
      {!compact && (
        <span className="min-w-0">
          <span className="block truncate text-[13px] font-medium leading-tight">{citation.title}</span>
          <span className="block text-[11px] text-muted-foreground truncate">
            {docTypeLabel(citation.doc_type)} · {citation.author} · {citation.date}
          </span>
        </span>
      )}
    </>
  );

  const cls = cn(
    'cite-chip flex items-center gap-2 rounded-xl glass shadow-glass px-2.5 py-1.5 max-w-[280px] hover:shadow-glass-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
    className
  );

  if (onOpen) {
    return (
      <motion.button type="button" whileHover={{ y: -2 }} onClick={() => onOpen(citation)} className={cls}>
        {inner}
      </motion.button>
    );
  }
  return (
    <motion.div whileHover={{ y: -2 }} className={cls}>
      {inner}
    </motion.div>
  );
}

export function CitationLinkChip({ docId, label }: { docId: string; label?: string }) {
  return (
    <Link
      to={`/documents?doc=${docId}`}
      className="inline-flex items-center gap-1.5 rounded-lg glass shadow-glass px-2 py-0.5 text-[11px] font-medium text-primary hover:shadow-glass-lg transition-shadow"
    >
      <FileText style={{ width: 11, height: 11 }} />
      {label ?? docId}
    </Link>
  );
}
