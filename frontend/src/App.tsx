import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AppLayout } from '@/components/AppLayout';
import LandingPage from '@/pages/LandingPage';
import PortalPage from '@/pages/PortalPage';
import ArchivistPage from '@/pages/ArchivistPage';
import TimelinePage from '@/pages/TimelinePage';
import DecisionsPage from '@/pages/DecisionsPage';
import PeoplePage from '@/pages/PeoplePage';
import DocumentsPage from '@/pages/DocumentsPage';
import KnowledgeRiskPage from '@/pages/KnowledgeRiskPage';
import IngestPage from '@/pages/IngestPage';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: { staleTime: 60_000, retry: 1, refetchOnWindowFocus: false },
  },
});

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/story" element={<LandingPage storyOnly />} />
          <Route element={<AppLayout />}>
            <Route path="/portal" element={<PortalPage />} />
            <Route path="/archivist" element={<ArchivistPage />} />
            <Route path="/timeline" element={<TimelinePage />} />
            <Route path="/decisions" element={<DecisionsPage />} />
            <Route path="/people" element={<PeoplePage />} />
            <Route path="/documents" element={<DocumentsPage />} />
            <Route path="/knowledge-risk" element={<KnowledgeRiskPage />} />
            <Route path="/admin/ingest" element={<IngestPage />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  );
}
