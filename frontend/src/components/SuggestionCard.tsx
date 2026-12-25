import { ReactNode } from 'react';
import { motion } from 'framer-motion';
import { LucideIcon } from 'lucide-react';
import { GlassCard } from '@/components/GlassCard';

interface SuggestionCardProps {
  icon: LucideIcon;
  title: string;
  description: string;
  onClick?: () => void;
  index?: number;
}

export function SuggestionCard({ icon: Icon, title, description, onClick, index = 0 }: SuggestionCardProps) {
  return (
    <motion.button
      type="button"
      onClick={onClick}
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: 0.08 * index, duration: 0.45, ease: [0.22, 1, 0.36, 1] }}
      whileHover={{ y: -4 }}
      className="text-left w-full rounded-2xl glass shadow-glass p-5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring transition-shadow hover:shadow-glass-lg"
    >
      <div className="flex items-start gap-3">
        <span className="grid place-items-center h-9 w-9 rounded-xl bg-primary/10 text-primary shrink-0">
          <Icon className="h-4.5 w-4.5" style={{ width: 18, height: 18 }} />
        </span>
        <div>
          <p className="font-semibold text-sm leading-snug">{title}</p>
          <p className="text-muted-foreground text-[13px] mt-1 leading-relaxed">{description}</p>
        </div>
      </div>
    </motion.button>
  );
}

interface StatTileProps {
  icon: LucideIcon;
  label: string;
  value: ReactNode;
  sub?: string;
  tone?: 'default' | 'warning' | 'danger';
  index?: number;
}

const toneClass = {
  default: 'text-primary bg-primary/10',
  warning: 'text-amber-600 dark:text-amber-400 bg-amber-500/10',
  danger: 'text-rose-600 dark:text-rose-400 bg-rose-500/10',
};

export function StatTile({ icon: Icon, label, value, sub, tone = 'default', index = 0 }: StatTileProps) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: 0.06 * index, duration: 0.45, ease: [0.22, 1, 0.36, 1] }}
    >
      <GlassCard className="p-5 h-full">
        <div className="flex items-center gap-2.5">
          <span className={`grid place-items-center h-8 w-8 rounded-lg ${toneClass[tone]}`}>
            <Icon style={{ width: 16, height: 16 }} />
          </span>
          <p className="text-[13px] font-medium text-muted-foreground">{label}</p>
        </div>
        <p className="text-3xl font-bold tracking-tight mt-3">{value}</p>
        {sub && <p className="text-xs text-muted-foreground mt-1">{sub}</p>}
      </GlassCard>
    </motion.div>
  );
}
