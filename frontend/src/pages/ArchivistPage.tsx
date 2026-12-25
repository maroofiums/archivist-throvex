import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { AnimatePresence, motion } from 'framer-motion';
import {
  BrainCircuit,
  Check,
  ChevronRight,
  Copy,
  ListOrdered,
  MessageSquarePlus,
  Mic,
  Paperclip,
  Plus,
  Send,
  ThumbsDown,
  ThumbsUp,
  Info,
  X,
} from 'lucide-react';
import { api } from '@/lib/api';
import { Citation, Confidence, DocumentMeta } from '@/types';
import { Orb } from '@/components/Orb';
import { GlassCard } from '@/components/GlassCard';
import { CitationChip } from '@/components/CitationChip';
import { SourcePanel } from '@/components/SourcePanel';
import { SuggestionCard } from '@/components/SuggestionCard';
import { Button } from '@/components/ui/button';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';
import { cn } from '@/lib/utils';

interface Message {
  id: string;
  role: 'user' | 'assistant';
  text: string;
  streaming?: boolean;
  thinkingStep?: string | null;
  confidence?: Confidence;
  citations?: Citation[];
  follow_ups?: string[];
  feedback?: 'up' | 'down';
  notice?: boolean;
}

interface Conversation {
  id: string;
  title: string;
  messages: Message[];
}

const defaultSuggestions = [
  { icon: BrainCircuit, title: 'Why did we change our freight vendor in Q3?', description: 'Decision, reasoning and the paper trail.' },
  { icon: BrainCircuit, title: 'What is our policy on emergency purchases?', description: 'Thresholds and who can approve.' },
  { icon: BrainCircuit, title: 'Who approved the 2025 warehouse lease?', description: 'Hub 2 Lahore sign-offs and logic.' },
  { icon: BrainCircuit, title: 'What do we know about Sara Malik\'s handover?', description: 'What was written down — and what was not.' },
];

const confidenceNote: Record<Confidence, string> = {
  high: 'Multiple consistent sources directly answer this question.',
  medium: 'Sources answer this partially, or come from a single document.',
  low: 'Weak or no direct evidence found in the records.',
};

function ConfidenceBadge({ confidence }: { confidence: Confidence }) {
  const tone =
    confidence === 'high'
      ? 'text-emerald-700 dark:text-emerald-400 bg-emerald-500/10'
      : confidence === 'medium'
        ? 'text-amber-700 dark:text-amber-400 bg-amber-500/10'
        : 'text-rose-700 dark:text-rose-400 bg-rose-500/10';
  return (
    <TooltipProvider delayDuration={0}>
      <Tooltip>
        <TooltipTrigger asChild>
          <span
            className={cn('inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-semibold capitalize', tone)}
            tabIndex={0}
          >
            {confidence} confidence
            <Info style={{ width: 11, height: 11 }} />
          </span>
        </TooltipTrigger>
        <TooltipContent side="top" className="max-w-[220px] text-[12px]">
          {confidenceNote[confidence]}
        </TooltipContent>
      </Tooltip>
    </TooltipProvider>
  );
}

/** Renders answer text, turning [1] markers into clickable citation buttons. */
function AnswerText({
  text,
  streaming,
  citations,
  onCitationClick,
}: {
  text: string;
  streaming?: boolean;
  citations?: Citation[];
  onCitationClick: (c: Citation) => void;
}) {
  const parts = useMemo(() => text.split(/(\[\d+\])/g), [text]);
  return (
    <div className={cn('text-[14px] leading-[1.75] whitespace-pre-wrap', streaming && 'caret')}>
      {parts.map((part, i) => {
        const m = part.match(/^\[(\d+)\]$/);
        if (m) {
          const n = parseInt(m[1]);
          const c = citations?.find((x) => x.id === n);
          return (
            <button
              key={i}
              type="button"
              onClick={() => c && onCitationClick(c)}
              disabled={!c}
              className="inline-flex items-center justify-center align-super mx-0.5 h-4 min-w-4 px-1 rounded-md bg-primary/15 text-primary text-[10px] font-bold hover:bg-primary/25 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              aria-label={`Open source ${n}`}
            >
              {n}
            </button>
          );
        }
        return <span key={i}>{part}</span>;
      })}
    </div>
  );
}

function AssistantMessage({
  message,
  onCitationClick,
  onFollowUp,
}: {
  message: Message;
  onCitationClick: (c: Citation) => void;
  onFollowUp: (q: string) => void;
}) {
  const [copied, setCopied] = useState(false);
  const [showReasoning, setShowReasoning] = useState(false);
  const citations = message.citations ?? [];
  const noSources = !message.streaming && citations.length === 0 && !message.notice;

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(message.text);
      setCopied(true);
      setTimeout(() => setCopied(false), 1600);
    } catch {
      /* clipboard unavailable */
    }
  };

  const rate = (rating: 'up' | 'down') => {
    if (message.feedback === rating) return;
    void api.sendFeedback(message.id, rating);
  };

  if (message.role !== 'assistant') return null;

  return (
    <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} className="max-w-[720px]">
      {/* Thinking state */}
      {message.streaming && message.thinkingStep && (
        <div className="flex items-center gap-3 py-2">
          <Orb size={36} thinking />
          <AnimatePresence mode="wait">
            <motion.p
              key={message.thinkingStep}
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              className="text-[13px] text-muted-foreground"
            >
              {message.thinkingStep}…
            </motion.p>
          </AnimatePresence>
        </div>
      )}

      {/* No-sources hard rule */}
      {noSources ? (
        <GlassCard className="p-5 border-amber-400/40 bg-amber-50/60 dark:bg-amber-500/5">
          <p className="text-[14px] font-medium leading-relaxed">
            I could not find this in the company records.
          </p>
          <p className="text-[13px] text-muted-foreground mt-2 leading-relaxed">
            I only answer from indexed documents, and I will not guess. Try rephrasing, or browse the{' '}
            <button onClick={() => onFollowUp('__documents__')} className="text-primary font-semibold underline underline-offset-2">
              document library
            </button>
            .
          </p>
        </GlassCard>
      ) : (
        message.text && (
          <GlassCard className="p-5">
            <AnswerText
              text={message.text}
              streaming={message.streaming}
              citations={citations}
              onCitationClick={onCitationClick}
            />

            {!message.streaming && (
              <>
                <div className="flex flex-wrap items-center gap-2 mt-4">
                  <ConfidenceBadge confidence={message.confidence ?? 'medium'} />
                </div>

                {citations.length > 0 && (
                  <div className="mt-4">
                    <p className="text-[11px] font-semibold uppercase tracking-widest text-muted-foreground mb-2">
                      Sources
                    </p>
                    <div className="flex flex-wrap gap-2">
                      {citations.map((c) => (
                        <CitationChip key={c.id} citation={c} onOpen={onCitationClick} />
                      ))}
                    </div>
                  </div>
                )}

                {message.follow_ups && message.follow_ups.length > 0 && (
                  <div className="mt-4">
                    <p className="text-[11px] font-semibold uppercase tracking-widest text-muted-foreground mb-2">
                      Suggested follow-ups
                    </p>
                    <div className="flex flex-wrap gap-2">
                      {message.follow_ups.map((f) => (
                        <button
                          key={f}
                          onClick={() => onFollowUp(f)}
                          className="rounded-full border border-border/70 bg-background/60 px-3 py-1.5 text-[12px] font-medium hover:bg-foreground/5 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                        >
                          {f}
                        </button>
                      ))}
                    </div>
                  </div>
                )}

                <div className="flex items-center gap-1 mt-4 pt-3 border-t border-border/60">
                  <Button variant="ghost" size="icon" className="h-8 w-8" onClick={copy} aria-label="Copy answer">
                    {copied ? <Check style={{ width: 14, height: 14 }} className="text-emerald-600" /> : <Copy style={{ width: 14, height: 14 }} />}
                  </Button>
                  <Button
                    variant="ghost"
                    size="icon"
                    className={cn('h-8 w-8', message.feedback === 'up' && 'text-emerald-600')}
                    onClick={() => rate('up')}
                    aria-label="Helpful"
                  >
                    <ThumbsUp style={{ width: 14, height: 14 }} />
                  </Button>
                  <Button
                    variant="ghost"
                    size="icon"
                    className={cn('h-8 w-8', message.feedback === 'down' && 'text-rose-600')}
                    onClick={() => rate('down')}
                    aria-label="Not helpful"
                  >
                    <ThumbsDown style={{ width: 14, height: 14 }} />
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    className="h-8 text-[12px] gap-1.5 ml-auto"
                    onClick={() => setShowReasoning((v) => !v)}
                    aria-expanded={showReasoning}
                  >
                    <ListOrdered style={{ width: 14, height: 14 }} />
                    Reasoning trail
                  </Button>
                </div>

                {showReasoning && citations.length > 0 && (
                  <div className="mt-3 rounded-xl bg-foreground/[0.04] p-4 space-y-2.5">
                    <p className="text-[11px] font-semibold uppercase tracking-widest text-muted-foreground">
                      Retrieved passages
                    </p>
                    {citations.map((c) => (
                      <div key={c.id} className="flex gap-3 items-start text-[12.5px]">
                        <span className="font-bold text-primary shrink-0">[{c.id}]</span>
                        <div className="min-w-0">
                          <p className="font-medium">{c.title}</p>
                          <p className="text-muted-foreground line-clamp-2">{c.snippet}</p>
                          <p className="text-[11px] text-muted-foreground mt-0.5">
                            Relevance {(c.score * 100).toFixed(0)}%
                          </p>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </>
            )}
          </GlassCard>
        )
      )}
    </motion.div>
  );
}

export default function ArchivistPage() {
  const location = useLocation() as { state?: { initialQuery?: string } };
  const [conversations, setConversations] = useState<Conversation[]>([
    { id: 'c1', title: 'New conversation', messages: [] },
  ]);
  const [activeId, setActiveId] = useState('c1');
  const [input, setInput] = useState('');
  const [focused, setFocused] = useState(false);
  const [selectedCitation, setSelectedCitation] = useState<Citation | null>(null);
  const [sourcePanelOpen, setSourcePanelOpen] = useState(true);
  const scrollRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const cancelRef = useRef<(() => void) | null>(null);

  const active = conversations.find((c) => c.id === activeId)!;
  const busy = active.messages.some((m) => m.streaming);

  const { data: sourceDoc } = useQuery({
    queryKey: ['doc', selectedCitation?.doc_id],
    queryFn: () => api.getDocument(selectedCitation!.doc_id),
    enabled: !!selectedCitation,
  });

  const scrollToBottom = useCallback(() => {
    const el = scrollRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, []);

  useEffect(scrollToBottom, [active.messages, scrollToBottom]);

  const updateMessage = useCallback(
    (convId: string, msgId: string, patch: Partial<Message> | ((m: Message) => Partial<Message>)) => {
      setConversations((prev) =>
        prev.map((c) =>
          c.id !== convId
            ? c
            : {
                ...c,
                messages: c.messages.map((m) =>
                  m.id === msgId ? { ...m, ...(typeof patch === 'function' ? patch(m) : patch) } : m
                ),
              }
        )
      );
    },
    []
  );

  const send = useCallback(
    (rawQuery: string, convId?: string) => {
      const query = rawQuery.trim();
      if (!query || busy) return;
      const targetId = convId ?? activeId;
      const userMsg: Message = { id: `u-${Date.now()}`, role: 'user', text: query };
      const aiMsg: Message = {
        id: `a-${Date.now()}`,
        role: 'assistant',
        text: '',
        streaming: true,
        thinkingStep: 'Searching the archive',
      };

      setConversations((prev) =>
        prev.map((c) =>
          c.id !== targetId
            ? c
            : {
                ...c,
                title: c.messages.length === 0 ? query.slice(0, 48) : c.title,
                messages: [...c.messages, userMsg, aiMsg],
              }
        )
      );
      setInput('');

      let citations: Citation[] = [];
      cancelRef.current?.();
      const cancel = api.streamChat(
        query,
        (token) =>
          updateMessage(targetId, aiMsg.id, (m) => ({ text: m.text + token })),
        (c) => {
          citations = c;
          updateMessage(targetId, aiMsg.id, { citations: c });
        },
        (meta) =>
          updateMessage(targetId, aiMsg.id, {
            streaming: false,
            id: meta.message_id || aiMsg.id,
            confidence: meta.confidence,
            follow_ups: meta.follow_ups,
            notice: meta.notice,
            thinkingStep: null,
          }),
        (step) => updateMessage(targetId, aiMsg.id, { thinkingStep: step })
      );
      void cancel;
      cancelRef.current = () => void cancel.then((fn) => fn());
    },
    [activeId, busy, updateMessage]
  );

  // Auto-send the question carried from portal/landing
  const initialQuery = location.state?.initialQuery;
  const sentRef = useRef(false);
  useEffect(() => {
    if (initialQuery && !sentRef.current) {
      sentRef.current = true;
      send(initialQuery);
    }
  }, [initialQuery, send]);

  const newChat = () => {
    const id = `c-${Date.now()}`;
    setConversations((prev) => [...prev, { id, title: 'New conversation', messages: [] }]);
    setActiveId(id);
    setSelectedCitation(null);
    setTimeout(() => inputRef.current?.focus(), 50);
  };

  const openCitation = (c: Citation) => {
    setSelectedCitation(c);
    setSourcePanelOpen(true);
  };

  const closeSourcePanel = () => {
    setSelectedCitation(null);
    setSourcePanelOpen(false);
  };

  const handleFollowUp = (q: string) => {
    if (q === '__documents__') {
      window.location.href = '/documents';
      return;
    }
    send(q);
  };

  const showEmpty = active.messages.length === 0;

  return (
    <div className="flex h-[calc(100vh-7.5rem)] -mt-1 gap-4">
      {/* Conversations panel */}
      <GlassCard strong className="hidden xl:flex w-60 shrink-0 flex-col p-3 overflow-hidden">
        <Button onClick={newChat} className="rounded-xl mb-3 gap-2" size="sm">
          <Plus style={{ width: 15, height: 15 }} />
          New chat
        </Button>
        <p className="text-[11px] font-semibold uppercase tracking-widest text-muted-foreground px-2 mb-2">
          Conversations
        </p>
        <div className="flex-1 overflow-auto space-y-1">
          {conversations
            .filter((c) => c.messages.length > 0)
            .map((c) => (
              <button
                key={c.id}
                onClick={() => setActiveId(c.id)}
                className={cn(
                  'w-full text-left rounded-xl px-3 py-2 text-[13px] font-medium truncate transition-colors',
                  c.id === activeId ? 'bg-foreground/8 shadow-glass' : 'hover:bg-foreground/5 text-muted-foreground'
                )}
              >
                {c.title}
              </button>
            ))}
          {conversations.every((c) => c.messages.length === 0) && (
            <p className="text-[12px] text-muted-foreground px-3 py-2">No conversations yet.</p>
          )}
        </div>
        <div className="pt-3 border-t border-border/60">
          <p className="text-[11px] text-muted-foreground leading-relaxed px-2">
            Connected to the live Archivist backend.
          </p>
        </div>
      </GlassCard>

      {/* Main chat column */}
      <div className="flex-1 min-w-0 flex flex-col gap-4">
        {!sourcePanelOpen && (
          <div className="flex justify-end">
            <Button variant="outline" size="sm" onClick={() => setSourcePanelOpen(true)}>
              Show sources
            </Button>
          </div>
        )}
        <div ref={scrollRef} className="flex-1 overflow-auto px-1">
          {showEmpty ? (
            <div className="h-full flex flex-col items-center justify-center text-center px-4">
              <Orb size={100} className="mb-6" />
              <h1 className="font-serif text-3xl font-medium tracking-tight">Ask the Archivist.</h1>
              <p className="text-muted-foreground text-[14px] mt-2 max-w-md leading-relaxed">
                Answers come only from the company records — every claim cited, every source one click away.
              </p>
              <div className="grid sm:grid-cols-2 gap-3 mt-8 w-full max-w-2xl">
                {defaultSuggestions.map((s, i) => (
                  <SuggestionCard key={s.title} {...s} index={i} onClick={() => send(s.title)} />
                ))}
              </div>
            </div>
          ) : (
            <div className="space-y-6 py-2 max-w-[860px]">
              {active.messages.map((m) =>
                m.role === 'user' ? (
                  <div key={m.id} className="flex justify-end">
                    <div className="rounded-2xl rounded-br-md bg-primary text-primary-foreground px-4 py-2.5 max-w-[75%] text-[14px] leading-relaxed">
                      {m.text}
                    </div>
                  </div>
                ) : (
                  <AssistantMessage
                    key={m.id}
                    message={m}
                    onCitationClick={openCitation}
                    onFollowUp={handleFollowUp}
                  />
                )
              )}
            </div>
          )}
        </div>

        {/* Input */}
        <div className={cn('rainbow-border', !focused && 'rainbow-border-idle')}>
          <div className="rounded-[1.45rem] glass-strong flex items-end gap-2 p-2.5">
            <Button
              variant="ghost"
              size="icon"
              className="rounded-full h-10 w-10 shrink-0"
              aria-label="Attach files"
            >
              <Paperclip style={{ width: 17, height: 17 }} />
            </Button>
            <textarea
              ref={inputRef}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onFocus={() => setFocused(true)}
              onBlur={() => setFocused(false)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault();
                  send(input);
                }
              }}
              placeholder={busy ? 'The Archivist is thinking…' : 'Ask about any decision, document or person…'}
              rows={1}
              aria-label="Ask the Archivist"
              className="flex-1 resize-none bg-transparent border-0 focus-visible:outline-none focus-visible:ring-0 text-[14px] leading-relaxed py-2.5 max-h-32 placeholder:text-muted-foreground"
            />
            <Button variant="ghost" size="icon" className="rounded-full h-10 w-10 shrink-0" aria-label="Voice input">
              <Mic style={{ width: 17, height: 17 }} />
            </Button>
            <Button
              size="icon"
              className="rounded-full h-10 w-10 shrink-0"
              onClick={() => send(input)}
              disabled={!input.trim() || busy}
              aria-label="Send question"
            >
              <Send style={{ width: 16, height: 16 }} />
            </Button>
          </div>
        </div>
        <p className="text-center text-[11px] text-muted-foreground -mt-2">
          The Archivist only answers from indexed documents. No sources, no answer.
        </p>
      </div>

      {/* Source panel */}
      {sourcePanelOpen && <div className="hidden lg:block w-[380px] shrink-0">
        <AnimatePresence>
          {selectedCitation && (
            <motion.div
              initial={{ opacity: 0, x: 24 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: 24 }}
              transition={{ duration: 0.3, ease: [0.22, 1, 0.36, 1] }}
              className="h-full"
            >
              <SourcePanel
                citation={selectedCitation}
                document={sourceDoc}
                onClose={closeSourcePanel}
              />
            </motion.div>
          )}
        </AnimatePresence>
        {!selectedCitation && (
          <GlassCard className="relative h-full grid place-items-center p-8 text-center">
            <Button
              variant="ghost"
              size="icon"
              onClick={closeSourcePanel}
              aria-label="Close source panel"
              className="absolute right-3 top-3"
            >
              <X style={{ width: 16, height: 16 }} />
            </Button>
            <div>
              <ChevronRight style={{ width: 20, height: 20 }} className="mx-auto text-muted-foreground mb-3" />
              <p className="text-[13px] font-medium">Source panel</p>
              <p className="text-[12px] text-muted-foreground mt-1 leading-relaxed max-w-[220px]">
                Click a citation number or chip to read the exact supporting passage in its document.
              </p>
            </div>
          </GlassCard>
        )}
      </div>}

      {/* Mobile source sheet */}
      {selectedCitation && (
        <div className="lg:hidden fixed inset-0 z-50 bg-background/60 backdrop-blur-sm" onClick={() => setSelectedCitation(null)}>
          <div
            className="absolute inset-x-3 bottom-3 top-16"
            onClick={(e) => e.stopPropagation()}
          >
            <SourcePanel citation={selectedCitation} document={sourceDoc} onClose={() => setSelectedCitation(null)} />
          </div>
        </div>
      )}
    </div>
  );
}
