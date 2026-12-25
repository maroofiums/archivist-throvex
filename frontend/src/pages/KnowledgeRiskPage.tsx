import { useMemo } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip as RTooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { ShieldAlert, TriangleAlert } from 'lucide-react';
import { api } from '@/lib/api';
import { GlassCard } from '@/components/GlassCard';
import { Skeleton } from '@/components/ui/skeleton';
import { StatTile } from '@/components/SuggestionCard';

function riskColor(score: number) {
  if (score >= 60) return 'hsl(0 74% 58%)';
  if (score >= 30) return 'hsl(38 92% 55%)';
  return 'hsl(160 64% 40%)';
}

export default function KnowledgeRiskPage() {
  const { data, isLoading, isError } = useQuery({ queryKey: ['knowledge-risk'], queryFn: api.getKnowledgeRisk });

  const stats = useMemo(() => {
    if (!data) return null;
    const critical = data.filter((d) => d.risk_score >= 60).length;
    const totalOrphans = data.reduce((s, d) => s + d.orphans_on_departure, 0);
    const byDept = new Map<string, number>();
    data.forEach((d) => byDept.set(d.department, Math.max(byDept.get(d.department) ?? 0, d.risk_score)));
    const avg = Math.round(data.reduce((s, d) => s + d.risk_score, 0) / data.length);
    return { critical, totalOrphans, avg, deptBars: Array.from(byDept, ([name, score]) => ({ name, score })) };
  }, [data]);

  if (isLoading) {
    return (
      <div className="max-w-5xl mx-auto space-y-6 pt-8">
        <Skeleton className="h-40 rounded-2xl" />
        <Skeleton className="h-72 rounded-2xl" />
      </div>
    );
  }
  if (isError || !data || !stats) {
    return (
      <GlassCard className="max-w-5xl mx-auto mt-8 p-6 text-[14px] text-destructive">
        Could not load the knowledge risk dashboard. Please try again.
      </GlassCard>
    );
  }

  return (
    <div className="max-w-5xl mx-auto">
      <header className="pt-8 pb-6">
        <p className="text-[12px] font-bold uppercase tracking-[0.25em] text-primary mb-2 flex items-center gap-2">
          <ShieldAlert style={{ width: 14, height: 14 }} />
          Knowledge Risk
        </p>
        <h1 className="font-serif text-4xl font-medium tracking-tight">If they left tomorrow, what leaves with them?</h1>
        <p className="text-muted-foreground mt-2 text-[15px] max-w-2xl leading-relaxed">
          A bus-factor view of the company: how much of the indexed record depends on each person, and what would
          be orphaned on their departure.
        </p>
      </header>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
        <StatTile icon={TriangleAlert} label="Critical exposures" value={stats.critical} sub="People with risk ≥ 60%" tone="danger" index={0} />
        <StatTile icon={ShieldAlert} label="Average risk score" value={`${stats.avg}%`} sub="Across all key people" tone="warning" index={1} />
        <StatTile icon={TriangleAlert} label="Documents orphanable" value={stats.totalOrphans} sub="If every key person left" index={2} />
        <StatTile icon={ShieldAlert} label="Departures in 2024-25" value={6} sub="Each one tested this metric" tone="warning" index={3} />
      </div>

      <GlassCard className="p-6 mb-8">
        <h2 className="font-semibold text-[15px] mb-1">Peak risk by department</h2>
        <p className="text-[12.5px] text-muted-foreground mb-4">
          Highest individual knowledge-risk score within each department.
        </p>
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={stats.deptBars} margin={{ top: 8, right: 8, left: -16, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
              <XAxis dataKey="name" tick={{ fontSize: 12, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} />
              <YAxis domain={[0, 100]} tick={{ fontSize: 12, fill: 'hsl(var(--muted-foreground))' }} axisLine={false} tickLine={false} />
              <RTooltip
                cursor={{ fill: 'hsl(var(--foreground) / 0.05)' }}
                contentStyle={{ background: 'hsl(var(--popover))', border: '1px solid hsl(var(--border))', borderRadius: 12, fontSize: 13 }}
                formatter={(v: number) => [`${v}%`, 'Risk']}
              />
              <Bar dataKey="score" radius={[8, 8, 0, 0]} maxBarSize={56}>
                {stats.deptBars.map((d) => (
                  <Cell key={d.name} fill={riskColor(d.score)} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </GlassCard>

      <div className="space-y-3">
        <h2 className="text-[13px] font-bold uppercase tracking-widest text-muted-foreground">
          Individuals, highest risk first
        </h2>
        {data.map((p) => (
          <GlassCard key={p.id} className="p-5">
            <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
              <div className="min-w-0 flex-1 basis-48">
                <p className="font-semibold text-[14.5px] truncate">
                  {p.name}
                  {p.last_departure && (
                    <span className="ml-2 text-[11px] font-bold text-rose-600 dark:text-rose-400 uppercase tracking-wide">
                      already departed
                    </span>
                  )}
                </p>
                <p className="text-[12.5px] text-muted-foreground truncate">
                  {p.role} · {p.department}
                </p>
              </div>
              <div className="flex gap-6 text-[12px] text-muted-foreground">
                <span>
                  <strong className="text-foreground">{p.documents_authored}</strong> docs
                </span>
                <span>
                  <strong className="text-foreground">{p.decisions_owned}</strong> decisions
                </span>
                <span>
                  <strong className="text-foreground">{p.orphans_on_departure}</strong> orphanable
                </span>
              </div>
              <div className="flex items-center gap-3 w-full sm:w-44">
                <div className="h-2 rounded-full bg-foreground/10 flex-1 overflow-hidden">
                  <div
                    className="h-full rounded-full transition-all"
                    style={{ width: `${p.risk_score}%`, background: riskColor(p.risk_score) }}
                  />
                </div>
                <span className="text-[12.5px] font-bold tabular-nums w-9 text-right">{p.risk_score}%</span>
              </div>
            </div>
          </GlassCard>
        ))}
      </div>
    </div>
  );
}
