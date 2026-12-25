import { useCallback, useRef, useState } from 'react';
import { motion } from 'framer-motion';
import { CheckCircle2, CloudUpload, FileUp, Loader2, XCircle } from 'lucide-react';
import { api } from '@/lib/api';
import { GlassCard } from '@/components/GlassCard';
import { Button } from '@/components/ui/button';
import { Progress } from '@/components/ui/progress';
import { useQuery } from '@tanstack/react-query';
import { cn } from '@/lib/utils';

interface FileEntry {
  name: string;
  size: number;
  status: 'queued' | 'processing' | 'indexed' | 'failed';
  progress: number;
}

function formatSize(bytes: number) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

export default function IngestPage() {
  const [dragging, setDragging] = useState(false);
  const [files, setFiles] = useState<FileEntry[]>([]);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const { data: stats, refetch } = useQuery({ queryKey: ['stats'], queryFn: api.getStats });
  const indexedCount = stats?.documents ?? 0;

  const processFiles = useCallback(async (list: File[]) => {
    if (list.length === 0) return;
    setError(null);
    setRunning(true);
    setFiles(list.map((f) => ({ name: f.name, size: f.size, status: 'queued', progress: 0 })));
    try {
      await api.uploadDocuments(list);
      void refetch();
      // Animate per-file progress locally for visible feedback
      for (let i = 0; i < list.length; i++) {
        setFiles((prev) => prev.map((f, j) => (j === i ? { ...f, status: 'processing', progress: 30 } : f)));
        await new Promise((r) => setTimeout(r, 450));
        setFiles((prev) => prev.map((f, j) => (j === i ? { ...f, status: 'indexed', progress: 100 } : f)));
      }
    } catch {
      setError('Upload failed. Check the files and try again.');
      setFiles((prev) => prev.map((f) => (f.status !== 'indexed' ? { ...f, status: 'failed' } : f)));
    } finally {
      setRunning(false);
    }
  }, [refetch]);

  const onDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragging(false);
    void processFiles(Array.from(e.dataTransfer.files));
  };

  return (
    <div className="max-w-3xl mx-auto">
      <header className="pt-8 pb-6">
        <p className="text-[12px] font-bold uppercase tracking-[0.25em] text-primary mb-2 flex items-center gap-2">
          <CloudUpload style={{ width: 14, height: 14 }} />
          Admin · Ingestion
        </p>
        <h1 className="font-serif text-4xl font-medium tracking-tight">Feed the archive.</h1>
        <p className="text-muted-foreground mt-2 text-[15px] max-w-xl leading-relaxed">
          Upload documents to the registry. Once indexed, they become searchable and citable in the Archivist.
        </p>
      </header>

      <div className="grid grid-cols-3 gap-4 mb-8">
        <GlassCard className="p-4 text-center">
          <p className="text-2xl font-bold tabular-nums">{indexedCount.toLocaleString()}</p>
          <p className="text-[12px] text-muted-foreground mt-0.5">Documents indexed</p>
        </GlassCard>
        <GlassCard className="p-4 text-center">
          <p className="text-2xl font-bold tabular-nums">{files.filter((f) => f.status === 'indexed').length}</p>
          <p className="text-[12px] text-muted-foreground mt-0.5">Just added</p>
        </GlassCard>
        <GlassCard className="p-4 text-center">
          <p className="text-2xl font-bold tabular-nums">{files.filter((f) => f.status === 'failed').length}</p>
          <p className="text-[12px] text-muted-foreground mt-0.5">Failures</p>
        </GlassCard>
      </div>

      <GlassCard
        strong
        className={cn(
          'p-10 border-2 border-dashed transition-colors',
          dragging ? 'border-primary bg-primary/5' : 'border-border/80'
        )}
      >
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
          className="flex flex-col items-center text-center"
        >
          <motion.div animate={dragging ? { scale: 1.08 } : { scale: 1 }} className="mb-4">
            <span className="grid place-items-center h-14 w-14 rounded-2xl bg-primary/10 text-primary">
              <FileUp style={{ width: 24, height: 24 }} />
            </span>
          </motion.div>
          <p className="font-semibold text-[15px]">Drag and drop documents here</p>
          <p className="text-[13px] text-muted-foreground mt-1">
            PDF, DOCX, TXT and EML are supported. Multiple files welcome.
          </p>
          <input
            ref={inputRef}
            type="file"
            multiple
            className="sr-only"
            aria-label="Choose files to upload"
            onChange={(e) => void processFiles(Array.from(e.target.files ?? []))}
          />
          <Button
            className="rounded-xl mt-5"
            onClick={() => inputRef.current?.click()}
            disabled={running}
          >
            Choose files
          </Button>
        </div>
      </GlassCard>

      {error && (
        <GlassCard className="mt-4 p-4 text-[13.5px] text-destructive flex items-center gap-2">
          <XCircle style={{ width: 15, height: 15 }} />
          {error}
        </GlassCard>
      )}

      {files.length > 0 && (
        <GlassCard className="mt-6 p-5">
          <div className="flex items-center justify-between mb-3">
            <h2 className="font-semibold text-[14.5px]">Ingestion queue</h2>
            {running ? (
              <span className="inline-flex items-center gap-2 text-[12.5px] text-muted-foreground">
                <Loader2 style={{ width: 13, height: 13 }} className="animate-spin" />
                Processing…
              </span>
            ) : (
              <span className="inline-flex items-center gap-2 text-[12.5px] text-emerald-600 dark:text-emerald-400 font-medium">
                <CheckCircle2 style={{ width: 13, height: 13 }} />
                {files.every((f) => f.status !== 'failed') ? 'Complete' : 'Finished with failures'}
              </span>
            )}
          </div>
          <div className="space-y-3">
            {files.map((f, i) => (
              <div key={`${f.name}-${i}`}>
                <div className="flex items-center justify-between text-[12.5px] mb-1.5">
                  <span className="font-medium truncate max-w-[60%]">{f.name}</span>
                  <span className="text-muted-foreground flex items-center gap-2 shrink-0">
                    {formatSize(f.size)}
                    {f.status === 'indexed' && <CheckCircle2 style={{ width: 13, height: 13 }} className="text-emerald-600" />}
                    {f.status === 'failed' && <XCircle style={{ width: 13, height: 13 }} className="text-destructive" />}
                    {f.status === 'processing' && <Loader2 style={{ width: 13, height: 13 }} className="animate-spin" />}
                  </span>
                </div>
                <Progress value={f.progress} className="h-1.5" />
              </div>
            ))}
          </div>
        </GlassCard>
      )}
    </div>
  );
}
