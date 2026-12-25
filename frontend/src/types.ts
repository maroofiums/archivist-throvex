export type DocType = 'email' | 'meeting' | 'policy' | 'contract' | 'report' | 'handover' | 'incident' | 'weekly_update' | 'vendor_memo' | 'customer_feedback' | 'document';

export interface DocumentMeta {
  id: string;
  title: string;
  doc_type: DocType;
  date: string;
  author: string;
  department: string;
  year: number;
  body: string;
  snippet?: string;
  page?: number;
}

export interface Citation {
  id: number;
  doc_id: string;
  title: string;
  doc_type: DocType;
  date: string;
  author: string;
  department: string;
  snippet: string;
  page?: number;
  score: number;
}

export type Confidence = 'high' | 'medium' | 'low';

export interface ChatResponse {
  conversation_id: string;
  message_id: string;
  answer: string;
  confidence: Confidence;
  citations: Citation[];
  follow_ups: string[];
  notice?: boolean; // greeting / general answer / empty library: shown without citations
}

export interface Stats {
  documents: number;
  people: number;
  alumni: number;
  decisions: number;
}

export interface Person {
  id: string;
  name: string;
  role: string;
  department: string;
  status: 'current' | 'alumni';
  joined: string;
  left?: string;
  email: string;
  documents_authored: number;
  decisions_owned: number;
  knowledge_risk: number; // 0-100
  tenure_years: number;
  location: string;
  successor?: string;
}

export interface Decision {
  id: string;
  title: string;
  date: string;
  owner: string;
  status: 'active' | 'superseded' | 'closed' | 'under_review';
  summary: string;
  reasoning: string;
  department: string;
  source_doc_ids: string[];
  featured?: boolean;
}

export interface TimelineEvent {
  id: string;
  year: number;
  date: string;
  title: string;
  description: string;
  category: 'milestone' | 'hire' | 'departure' | 'decision' | 'growth';
  document_ids: string[];
}

export interface KnowledgeRiskEntry {
  id: string;
  name: string;
  department: string;
  role: string;
  risk_score: number;
  documents_authored: number;
  decisions_owned: number;
  orphans_on_departure: number;
  last_departure?: string;
}

export interface IngestionJob {
  id: string;
  files: { name: string; size: number; status: 'queued' | 'processing' | 'indexed' | 'failed'; progress: number }[];
  started: string;
  status: 'running' | 'complete';
}

export interface ChatEvent {
  type: 'token' | 'citations' | 'done' | 'step';
  label?: string;
  notice?: boolean;
  token?: string;
  citations?: Citation[];
  conversation_id?: string;
  message_id?: string;
  confidence?: Confidence;
  follow_ups?: string[];
}

