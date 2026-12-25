import { cn } from '@/lib/utils';

interface OrbProps {
  size?: number;
  thinking?: boolean;
  className?: string;
}

export function Orb({ size = 96, thinking = false, className }: OrbProps) {
  return (
    <div className={cn('orb-wrap', className)} style={{ width: size, height: size }} aria-hidden="true">
      <div className={cn('orb w-full h-full', thinking && 'orb-thinking')} style={{ width: size, height: size }} />
    </div>
  );
}
