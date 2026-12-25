import { forwardRef, HTMLAttributes } from 'react';
import { cn } from '@/lib/utils';

interface GlassCardProps extends HTMLAttributes<HTMLDivElement> {
  strong?: boolean;
}

export const GlassCard = forwardRef<HTMLDivElement, GlassCardProps>(
  ({ className, strong, ...props }, ref) => (
    <div
      ref={ref}
      className={cn('rounded-2xl shadow-glass', strong ? 'glass-strong' : 'glass', className)}
      {...props}
    />
  )
);
GlassCard.displayName = 'GlassCard';
