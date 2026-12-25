import type {
  ChatResponse,
  ChatEvent,
  Citation,
  Decision,
  DocumentMeta,
  IngestionJob,
  KnowledgeRiskEntry,
  Person,
  Stats,
  TimelineEvent,
} from '@/types';

// Production uses the same origin. Vite can proxy API calls to the backend in dev.
const BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? (import.meta.env.PROD ? window.location.origin : '');
async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`, init);
  if (!res.ok) throw new Error(`API ${res.status}: ${path}`);
  return res.json() as Promise<T>;
}

export const api = {
  async getDocuments(params: {
    query?: string;
    type?: string;
    year?: string;
    author?: string;
    department?: string;
    page?: number;
  }): Promise<{ items: DocumentMeta[]; total: number; page: number }> {
    {
      const qs = new URLSearchParams(
        Object.entries(params).filter(([, v]) => v) as [string, string][]
      ).toString();
      return req(`/api/documents?${qs}`);
    }
  },

  async getDocument(id: string): Promise<DocumentMeta> {
    return req(`/api/documents/${id}`);
  },

  async getPeople(): Promise<Person[]> {
    return req('/api/people');
  },

  async getDecisions(): Promise<Decision[]> {
    return req('/api/decisions');
  },

  async getTimeline(): Promise<TimelineEvent[]> {
    return req('/api/timeline');
  },

  async getKnowledgeRisk(): Promise<KnowledgeRiskEntry[]> {
    return req('/api/knowledge-risk');
  },

  async sendChat(query: string, conversationId?: string): Promise<ChatResponse> {
    {
      return req('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ conversation_id: conversationId, query }),
      });
    }
  },

  async streamChat(
    query: string,
    onToken: (t: string) => void,
    onCitations: (c: Citation[]) => void,
    onDone: (meta: Omit<ChatResponse, 'answer' | 'citations'>) => void,
    thinkingCb?: (step: string, i: number) => void
  ): Promise<() => void> {
    {
      const controller = new AbortController();
      (async () => {
        try {
          const res = await fetch(`${BASE_URL}/api/chat/stream`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ query }),
            signal: controller.signal,
          });
          const reader = res.body!.getReader();
          const decoder = new TextDecoder();
          let buf = '';
          for (;;) {
            const { done, value } = await reader.read();
            if (done) break;
            buf += decoder.decode(value, { stream: true });
            const events = buf.split('\n\n');
            buf = events.pop() ?? '';
            for (const e of events) {
              const line = e.split('\n').find((l) => l.startsWith('data: '));
              if (!line) continue;
              const ev = JSON.parse(line.slice(6)) as ChatEvent;
              if (ev.type === 'step' && ev.label) thinkingCb?.(ev.label, 0);
              if (ev.type === 'token' && ev.token) onToken(ev.token);
              if (ev.type === 'citations' && ev.citations) onCitations(ev.citations);
              if (ev.type === 'done')
                onDone({
                  conversation_id: ev.conversation_id ?? '',
                  message_id: ev.message_id ?? '',
                  confidence: ev.confidence ?? 'medium',
                  follow_ups: ev.follow_ups ?? [],
                  notice: ev.notice ?? false,
                });
            }
          }
        } catch {
          /* aborted or network error */
        }
      })();
      return () => controller.abort();
    }
  },

  async sendFeedback(messageId: string, rating: 'up' | 'down'): Promise<void> {
    {
      await req('/api/feedback', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message_id: messageId, rating }),
      });
      return;
    }
  },

  async uploadDocuments(files: File[]): Promise<IngestionJob> {
    {
      const form = new FormData();
      files.forEach((f) => form.append('files', f));
      const r = await req<{ added: unknown[]; errors: { filename: string; error: string }[] }>(
        '/api/documents/upload',
        { method: 'POST', body: form }
      );
      if (r.errors?.length && !r.added?.length) throw new Error(r.errors[0].error);
      return {
        id: `job-${Date.now()}`,
        status: 'complete',
        started: new Date().toISOString(),
        files: files.map((f) => ({ name: f.name, size: f.size, status: 'indexed' as const, progress: 100 })),
      };
    }
  },

  async getStats(): Promise<Stats> {
    return req('/api/stats');
  },

  async getHealth(): Promise<boolean> {
    try {
      await req('/api/health');
      return true;
    } catch {
      return false;
    }
  },
};
