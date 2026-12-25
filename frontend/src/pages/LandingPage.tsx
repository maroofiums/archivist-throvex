import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { motion, useScroll, useTransform, MotionValue } from 'framer-motion';
import { ArrowRight, FileText, LogOut, HelpCircle, BrainCircuit } from 'lucide-react';
import { useQuery } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { Button } from '@/components/ui/button';
import { Orb } from '@/components/Orb';

function useSectionInView() {
  const ref = useRef<HTMLElement>(null);
  const [inView, setInView] = useState(false);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const obs = new IntersectionObserver(([e]) => e.isIntersecting && setInView(true), {
      threshold: 0.3,
    });
    obs.observe(el);
    return () => obs.disconnect();
  }, []);
  return { ref, inView };
}

function Chapter({
  index,
  kicker,
  title,
  children,
  visual,
}: {
  index: string;
  kicker: string;
  title: string;
  children: React.ReactNode;
  visual: React.ReactNode;
}) {
  const { ref, inView } = useSectionInView();
  return (
    <section
      ref={ref}
      id={`chapter-${Number(index)}`}
      className="min-h-[92vh] flex items-center py-20 px-6"
      aria-label={`Chapter ${index}: ${title}`}
    >
      <div className="max-w-6xl mx-auto w-full grid lg:grid-cols-2 gap-12 lg:gap-20 items-center">
        <motion.div
          initial={{ opacity: 0, y: 32 }}
          animate={inView ? { opacity: 1, y: 0 } : {}}
          transition={{ duration: 0.8, ease: [0.22, 1, 0.36, 1] }}
        >
          <p className="text-[12px] font-bold uppercase tracking-[0.25em] text-primary mb-4">
            Chapter {index} — {kicker}
          </p>
          <h2 className="font-serif text-4xl sm:text-5xl font-medium tracking-tight text-balance leading-[1.15]">
            {title}
          </h2>
          <div className="mt-6 text-muted-foreground text-[15.5px] leading-[1.75] space-y-4 max-w-lg">
            {children}
          </div>
        </motion.div>
        <motion.div
          initial={{ opacity: 0, scale: 0.96 }}
          animate={inView ? { opacity: 1, scale: 1 } : {}}
          transition={{ duration: 0.9, delay: 0.15, ease: [0.22, 1, 0.36, 1] }}
        >
          {visual}
        </motion.div>
      </div>
    </section>
  );
}

function EmailVisual({ lines, from, subject }: { lines: string[]; from: string; subject: string }) {
  return (
    <div className="rounded-2xl glass shadow-glass-lg p-6 max-w-md mx-auto w-full">
      <div className="flex items-center gap-2 mb-4">
        <span className="h-2.5 w-2.5 rounded-full bg-rose-400/80" />
        <span className="h-2.5 w-2.5 rounded-full bg-amber-400/80" />
        <span className="h-2.5 w-2.5 rounded-full bg-emerald-400/80" />
      </div>
      <p className="text-[12px] text-muted-foreground">From: {from}</p>
      <p className="text-[13px] font-semibold mt-1">{subject}</p>
      <div className="mt-4 space-y-2.5 border-t border-border/60 pt-4">
        {lines.map((l, i) => (
          <motion.p
            key={i}
            initial={{ opacity: 0 }}
            whileInView={{ opacity: 1 }}
            viewport={{ once: true }}
            transition={{ delay: 0.3 + i * 0.35, duration: 0.6 }}
            className="text-[13px] leading-relaxed text-foreground/80"
          >
            {l}
          </motion.p>
        ))}
      </div>
    </div>
  );
}

function useParallax(value: MotionValue<number>, distance: number) {
  return useTransform(value, [0, 1], [-distance, distance]);
}

export default function LandingPage({ storyOnly = false }: { storyOnly?: boolean }) {
  const { scrollYProgress } = useScroll();
  const heroOrbY = useParallax(scrollYProgress, 40);
  const [typed, setTyped] = useState('');
  const { data: stats } = useQuery({ queryKey: ['stats'], queryFn: api.getStats });
  const documentCount = stats?.documents;
  const question = 'Why did we change our freight vendor in Q3?';

  useEffect(() => {
    if (scrollYProgress.get() < 0.55) return;
    const unsub = scrollYProgress.on('change', () => {});
    return unsub;
  }, [scrollYProgress]);

  // typewriter for chapter 4 (runs on mount, cheap and harmless)
  useEffect(() => {
    let i = 0;
    const id = setInterval(() => {
      i++;
      setTyped(question.slice(0, i));
      if (i >= question.length) clearInterval(id);
    }, 60);
    return () => clearInterval(id);
  }, []);

  return (
    <div className="relative">
      <div className="mesh-bg" aria-hidden="true" />

      {/* HERO */}
      <section className="min-h-screen flex flex-col items-center justify-center text-center px-6 relative">
        <motion.div
          initial={{ opacity: 0, scale: 0.8 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 1.1, ease: [0.22, 1, 0.36, 1] }}
          style={{ y: heroOrbY }}
        >
          <Orb size={130} />
        </motion.div>

        <motion.div
          initial={{ opacity: 0, y: 24 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.25, duration: 0.8, ease: [0.22, 1, 0.36, 1] }}
          className="mt-10"
        >
          <p className="text-[12px] font-bold uppercase tracking-[0.3em] text-primary mb-5">
            {storyOnly ? 'Vantora Logistics · Our story' : 'Vantora Logistics · Internal Knowledge System'}
          </p>
          <h1 className="font-serif text-5xl sm:text-7xl font-medium tracking-tight text-balance leading-[1.08]">
            When people leave,
            <br />
            <span className="bg-gradient-to-r from-primary via-accent to-primary bg-clip-text text-transparent">
              knowledge stays.
            </span>
          </h1>
          <p className="mt-4 text-muted-foreground text-[15px]">
            One question, every answer, all the sources.
          </p>
          <p className="mt-6 max-w-xl mx-auto text-[15.5px] leading-[1.75] text-muted-foreground text-balance">
            {storyOnly
              ? 'Six years of decisions, a departing colleague, and the records that helped the next person find the reasoning.'
              : `The Archivist answers questions using ${documentCount === undefined ? 'the indexed company archive' : `${documentCount.toLocaleString()} indexed documents`} — always with sources. This is the story of why it exists.`}
          </p>
        </motion.div>

        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 0.7, duration: 0.8 }}
          className="mt-10 flex flex-col sm:flex-row items-center gap-4"
        >
          <Button asChild size="lg" className="rounded-2xl h-12 px-7 text-[15px] shadow-glass-lg">
            <Link to="/portal">
              Enter Vantora
              <ArrowRight style={{ width: 17, height: 17 }} className="ml-2" />
            </Link>
          </Button>
          <Link
            to={storyOnly ? '/' : '/story'}
            className="text-sm text-muted-foreground hover:text-foreground transition-colors underline-offset-4 hover:underline"
          >
            {storyOnly ? 'Back to welcome page' : 'Read our story'}
          </Link>
        </motion.div>

        <motion.div
          animate={{ y: [0, 8, 0] }}
          transition={{ repeat: Infinity, duration: 2.2, ease: 'easeInOut' }}
          className="absolute bottom-8"
          aria-hidden="true"
        >
          <div className="h-8 w-px bg-gradient-to-b from-foreground/30 to-transparent" />
        </motion.div>
      </section>

      {/* CHAPTER 1 — The Resignation */}
      <Chapter
        index="01"
        kicker="The Resignation"
        title="After six years, Sara Malik says goodbye."
        visual={
          <EmailVisual
            from="sara.malik@vantora.com"
            subject="Farewell — moving on"
            lines={[
              'Today is my last day at Vantora after six years.',
              'To the procurement team — everything I would want you to know is written down somewhere.',
              'Please keep writing things down; it is the only way decisions survive the people who made them.',
            ]}
          />
        }
      >
        <p>
          June 2025. Vantora Logistics is 240 people across three hubs, built over six years of emails, meeting
          notes, policies and contracts — {documentCount === undefined ? 'a growing archive' : `${documentCount.toLocaleString()} indexed documents`} of accumulated reasoning.
        </p>
        <p>
          Sara Malik, Head of Procurement, leaves. Her farewell lands softly. Within a week her desk is empty,
          and the vendor files pass to no one, because there is no one to pass them to.
        </p>
      </Chapter>

      {/* CHAPTER 2 — The Gap */}
      <Chapter
        index="02"
        kicker="The Gap"
        title="“I don't know, Sara handled that.”"
        visual={
          <div className="max-w-md mx-auto space-y-4">
            {[
              { who: 'Zara Ahmed, Logistics', text: 'Why did we pick BlueHarbor in 2022? Sara managed that from the start.' },
              { who: 'Sana Iqbal, Procurement', text: 'The Sehr Pack pricing? She negotiated it directly. There is no file.' },
              { who: 'Imran Sheikh, VP Operations', text: 'Half the vendor history is in her head. We are now reading our own records and finding gaps.' },
            ].map((q, i) => (
              <motion.div
                key={i}
                initial={{ opacity: 0, x: 24 }}
                whileInView={{ opacity: 1, x: 0 }}
                viewport={{ once: true }}
                transition={{ delay: i * 0.25, duration: 0.6, ease: [0.22, 1, 0.36, 1] }}
                className="rounded-2xl glass shadow-glass p-5"
              >
                <p className="text-[13.5px] leading-relaxed">“{q.text}”</p>
                <p className="text-[11px] font-semibold uppercase tracking-widest text-muted-foreground mt-3">
                  {q.who}
                </p>
              </motion.div>
            ))}
            <motion.div
              initial={{ opacity: 0 }}
              whileInView={{ opacity: 1 }}
              viewport={{ once: true }}
              transition={{ delay: 1.1, duration: 0.6 }}
              className="flex items-center gap-3 text-[13px] text-muted-foreground px-2 pt-2"
            >
              <HelpCircle style={{ width: 15, height: 15 }} />
              Decisions with no explanation, scattered across {documentCount === undefined ? 'the archive' : `${documentCount.toLocaleString()} documents`} no one can search.
            </motion.div>
          </div>
        }
      >
        <p>
          The decisions did not disappear. The documents are all still there — the escalation emails, the vendor
          reviews, the policy memos. What left was the thread that connects them.
        </p>
        <p>
          Ask why anything happened between 2019 and 2025 and the answer circles back to one empty desk. Six
          senior people gone; their reasoning unrecorded, unsearchable, at risk.
        </p>
      </Chapter>

      {/* CHAPTER 3 — The New Hire */}
      <Chapter
        index="03"
        kicker="The New Hire"
        title="Ayaan's first day starts with a question."
        visual={
          <div className="rounded-2xl glass shadow-glass-lg p-6 max-w-md mx-auto">
            <div className="flex items-center gap-4">
              <div className="grid place-items-center h-14 w-14 rounded-2xl bg-gradient-to-br from-primary/70 to-accent/60 text-primary-foreground font-bold">
                AR
              </div>
              <div>
                <p className="font-semibold">Ayaan Raza</p>
                <p className="text-[13px] text-muted-foreground">Procurement Analyst · joined 5 January 2026</p>
              </div>
            </div>
            <div className="mt-5 border-t border-border/60 pt-4 text-[13px] text-muted-foreground leading-relaxed">
              <p>
                First procurement hire since Sara left. Week one, day one — the onboarding plan says read the
                vendor policy, shadow operations, review the Q3 vendor file.
              </p>
              <p className="mt-3 font-medium text-foreground">
                Nobody around him knows why the freight vendor changed. Sara handled that.
              </p>
            </div>
          </div>
        }
      >
        <p>
          January 2026. Ayaan Raza joins as a Procurement Analyst. On day one, he asks the obvious question:{' '}
          <em>why did we change our freight vendor in Q3?</em>
        </p>
        <p>
          The people around him were not in the room. The decision was made in a meeting six months before he
          arrived, by people who are gone.
        </p>
      </Chapter>

      {/* CHAPTER 4 — The Archivist */}
      <Chapter
        index="04"
        kicker="The Archivist"
        title="The answer arrives — with its sources."
        visual={
          <div className="max-w-md mx-auto w-full">
            <div className="rounded-2xl glass-strong shadow-glass-lg p-5">
              <div className="flex items-center gap-3">
                <Orb size={40} thinking />
                <p className="text-[13.5px] font-medium flex-1 min-h-[1.2em]">
                  {typed}
                  <span className="caret" />
                </p>
              </div>
              <motion.div
                initial={{ opacity: 0, y: 10 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true }}
                transition={{ delay: 2.6, duration: 0.7 }}
              >
                <p className="text-[13px] leading-relaxed text-foreground/85 mt-4 border-t border-border/60 pt-4">
                  BlueHarbor missed three SLAs in Q2 2025, a documentation error held 14 containers for 9 days,
                  and Kestrel quoted 12% lower with penalty clauses. The switch followed Vendor Management
                  Policy v3, Section 4.
                </p>
                <div className="flex flex-wrap gap-2 mt-4">
                  {['Escalation email, Jun 18', 'Q2 vendor review notes', 'Policy v3, §4'].map((s, i) => (
                    <span
                      key={i}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-primary/10 text-primary px-2.5 py-1 text-[11px] font-semibold"
                    >
                      <FileText style={{ width: 11, height: 11 }} />[{i + 1}] {s}
                    </span>
                  ))}
                </div>
              </motion.div>
            </div>
          </div>
        }
      >
        <p>
          Ayaan opens the Archivist and types the question. It searches the registry, reads the escalation email,
          the Q2 vendor review minutes, and the policy that authorised the switch.
        </p>
        <p>
          Seconds later: a clear answer with numbered citations, each one linked to the exact document and
          passage. If it cannot find a source, it says so — it never guesses.
        </p>
      </Chapter>

      {/* FINAL CTA */}
      <section className="min-h-[70vh] flex flex-col items-center justify-center text-center px-6 pb-24">
        <motion.div
          initial={{ opacity: 0, y: 24 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true }}
          transition={{ duration: 0.8, ease: [0.22, 1, 0.36, 1] }}
        >
          <Orb size={90} />
          <h2 className="font-serif text-3xl sm:text-5xl font-medium tracking-tight mt-8 text-balance">
            {documentCount === undefined ? 'The archive' : documentCount.toLocaleString()} {documentCount === 1 ? 'document' : 'documents'}. Six years of reasoning.
            <br />
            One question away.
          </h2>
          <p className="mt-4 text-muted-foreground max-w-md mx-auto text-[15px] leading-relaxed">
            Step into the Vantora internal portal and ask the Archivist yourself.
          </p>
          <Button asChild size="lg" className="rounded-2xl h-12 px-8 mt-8 text-[15px] shadow-glass-lg">
            <Link to="/portal">
              <BrainCircuit style={{ width: 18, height: 18 }} className="mr-2" />
              Enter Vantora
            </Link>
          </Button>
          <p className="mt-10 text-[12px] text-muted-foreground flex items-center justify-center gap-1.5">
            <LogOut style={{ width: 12, height: 12 }} />
            A fictional company. Every document, decision and person in this world is invented for the story.
          </p>
        </motion.div>
      </section>
    </div>
  );
}
