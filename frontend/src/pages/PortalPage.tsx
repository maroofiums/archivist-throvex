import { useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  BrainCircuit,
  FileText,
  GitCommitHorizontal,
  Scale,
  ShieldAlert,
  Truck,
  Users,
  Vault,
} from 'lucide-react';
import { api } from '@/lib/api';
import { Orb } from '@/components/Orb';
import { GlassCard } from '@/components/GlassCard';
import { SuggestionCard, StatTile } from '@/components/SuggestionCard';

const suggestions = [
  {
    icon: Truck,
    title: 'Why did we change our freight vendor in Q3?',
    description: 'The BlueHarbor to Kestrel Cargo decision, with the paper trail.',
  },
  {
    icon: Scale,
    title: 'What is our policy on emergency purchases?',
    description: 'Approval thresholds and the vacant-role clause.',
  },
  {
    icon: Vault,
    title: 'Who approved the 2025 warehouse lease?',
    description: 'Hub 2 Lahore — sign-offs and reasoning.',
  },
];

export default function PortalPage() {
  const navigate = useNavigate();
  const { data: stats } = useQuery({ queryKey: ['stats'], queryFn: api.getStats });
  const { data: risk } = useQuery({ queryKey: ['knowledge-risk'], queryFn: api.getKnowledgeRisk });
  const topRisk = risk?.[0];

  const ask = (q: string) =>
    navigate('/archivist', { state: { initialQuery: q } });

  return (
    <div className="max-w-5xl mx-auto">
      <div className="flex flex-col items-center text-center pt-10 pb-8">
        <Orb size={110} className="mb-8" />
        <p className="text-[12px] font-bold uppercase tracking-[0.25em] text-primary mb-3">
          Vantora Logistics · Internal Portal
        </p>
        <h1 className="font-serif text-4xl sm:text-5xl font-medium tracking-tight text-balance">
          Good morning, Ayaan.
        </h1>
        <p className="mt-3 text-muted-foreground max-w-lg text-[15px] leading-relaxed">
          Ask the Archivist anything about the company. Every answer comes with the documents behind it.
        </p>
      </div>

      <GlassCard strong className="p-4 mb-10">
        <button
          type="button"
          onClick={() => ask('Why did we change our freight vendor in Q3?')}
          className="w-full rounded-xl border border-border/70 bg-background/70 px-4 py-3 text-left text-sm text-muted-foreground hover:bg-background transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          Ask a question about the company records...
        </button>
      </GlassCard>

      <div className="grid sm:grid-cols-3 gap-4 mb-12">
        {suggestions.map((s, i) => (
          <SuggestionCard key={s.title} {...s} index={i} onClick={() => ask(s.title)} />
        ))}
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-12">
        <StatTile icon={FileText} label="Documents indexed" value={stats?.documents ?? 0} sub="Emails, notes, policies, contracts, reports" index={0} />
        <StatTile icon={GitCommitHorizontal} label="Decisions recorded" value={stats?.decisions ?? 0} sub="With owners, reasoning and sources" index={1} />
        <StatTile icon={Users} label="People" value={stats?.people ?? 0} sub={`${stats?.alumni ?? 0} alumni with tied knowledge`} index={2} />
        <StatTile
          icon={ShieldAlert}
          label="Knowledge at risk"
          value={topRisk ? `${topRisk.risk_score}%` : '—'}
          sub={topRisk ? `Highest: ${topRisk.name}` : undefined}
          tone="danger"
          index={3}
        />
      </div>

      <GlassCard className="p-6 flex flex-col sm:flex-row items-start sm:items-center gap-4 justify-between">
        <div className="flex items-start gap-4">
          <span className="grid place-items-center h-10 w-10 rounded-xl bg-primary/10 text-primary shrink-0">
            <BrainCircuit style={{ width: 18, height: 18 }} />
          </span>
          <div>
            <p className="font-semibold text-[15px]">New here? Start with the tour.</p>
            <p className="text-[13px] text-muted-foreground mt-0.5">
              The Archivist indexes the full registry and always cites its sources — no sources, no answer.
            </p>
          </div>
        </div>
        <button
          onClick={() => navigate('/archivist')}
          className="text-sm font-semibold text-primary hover:underline underline-offset-4 shrink-0"
        >
          Open the Archivist
        </button>
      </GlassCard>
    </div>
  );
}
