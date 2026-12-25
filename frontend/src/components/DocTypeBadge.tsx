import { Badge } from '@/components/ui/badge';
import { cn } from '@/lib/utils';

const typeLabel: Record<string, string> = {
  email: 'Email',
  meeting: 'Meeting note',
  policy: 'Policy',
  contract: 'Contract',
  report: 'Report',
  handover: 'Handover note',
  incident: 'Incident report',
  weekly_update: 'Weekly update',
  vendor_memo: 'Vendor memo',
  customer_feedback: 'Customer feedback',
  document: 'Document',
};

const typeClass: Record<string, string> = {
  email: 'bg-sky-100 text-sky-800 dark:bg-sky-500/15 dark:text-sky-300',
  meeting: 'bg-amber-100 text-amber-900 dark:bg-amber-500/15 dark:text-amber-300',
  policy: 'bg-violet-100 text-violet-900 dark:bg-violet-500/15 dark:text-violet-300',
  contract: 'bg-emerald-100 text-emerald-900 dark:bg-emerald-500/15 dark:text-emerald-300',
  report: 'bg-rose-100 text-rose-900 dark:bg-rose-500/15 dark:text-rose-300',
  handover: 'bg-orange-100 text-orange-900 dark:bg-orange-500/15 dark:text-orange-300',
  incident: 'bg-red-100 text-red-900 dark:bg-red-500/15 dark:text-red-300',
};

export function DocTypeBadge({ type, className }: { type: string; className?: string }) {
  return (
    <Badge variant="secondary" className={cn('rounded-full font-medium border-0', typeClass[type] ?? '', className)}>
      {typeLabel[type] ?? type}
    </Badge>
  );
}

export function docTypeLabel(type: string) {
  return typeLabel[type] ?? type;
}
