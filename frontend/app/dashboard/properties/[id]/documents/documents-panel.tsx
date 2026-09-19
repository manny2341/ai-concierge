"use client";

import { useEffect, useTransition } from "react";
import { useRouter } from "next/navigation";
import { deleteDocumentAction, uploadDocumentAction } from "@/lib/actions";
import { UploadForm } from "./upload-form";
import type { DocumentJson } from "@/lib/api";

const STATUS_STYLE: Record<DocumentJson["status"], string> = {
  pending: "bg-yellow-100 text-yellow-800",
  processing: "bg-blue-100 text-blue-800",
  ready: "bg-green-100 text-green-800",
  failed: "bg-red-100 text-red-800",
};

function formatBytes(n: number): string {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / (1024 * 1024)).toFixed(1)} MB`;
}

export function DocumentsPanel({
  propertyId,
  documents,
}: {
  propertyId: string;
  documents: DocumentJson[];
}) {
  const router = useRouter();
  const [pending, start] = useTransition();

  // Poll while any document is still ingesting.
  useEffect(() => {
    const inflight = documents.some(
      (d) => d.status === "pending" || d.status === "processing",
    );
    if (!inflight) return;
    const timer = setInterval(() => router.refresh(), 2000);
    return () => clearInterval(timer);
  }, [documents, router]);

  return (
    <>
      <section className="rounded-lg border border-border bg-background p-6">
        <h2 className="mb-3 font-semibold">Upload a document</h2>
        <p className="mb-4 text-sm text-muted-foreground">
          PDFs, DOCX, plain text, or Markdown up to 32 MB. Once ingested, the AI
          uses the content to answer guest questions.
        </p>
        <UploadForm propertyId={propertyId} action={uploadDocumentAction} />
      </section>

      <section className="rounded-lg border border-border bg-background">
        <div className="border-b border-border p-4">
          <h2 className="font-semibold">Documents ({documents.length})</h2>
        </div>
        {documents.length === 0 ? (
          <div className="p-6 text-center text-sm text-muted-foreground">
            No documents yet. Upload house rules, FAQs, tenancy agreements, etc.
          </div>
        ) : (
          <table className="w-full text-sm">
            <thead className="bg-secondary/40 text-left text-xs uppercase tracking-wide text-muted-foreground">
              <tr>
                <th className="px-4 py-2">Title</th>
                <th className="px-4 py-2">Type</th>
                <th className="px-4 py-2">Size</th>
                <th className="px-4 py-2">Status</th>
                <th className="px-4 py-2">Chunks</th>
                <th className="px-4 py-2"></th>
              </tr>
            </thead>
            <tbody>
              {documents.map((d) => (
                <tr key={d.id} className="border-t border-border">
                  <td className="px-4 py-3">
                    <a
                      href={d.source_url}
                      target="_blank"
                      rel="noreferrer noopener"
                      className="font-medium hover:underline"
                    >
                      {d.title}
                    </a>
                  </td>
                  <td className="px-4 py-3 text-muted-foreground">
                    {d.mime_type.split("/").pop()}
                  </td>
                  <td className="px-4 py-3 text-muted-foreground">
                    {formatBytes(d.byte_size)}
                  </td>
                  <td className="px-4 py-3">
                    <span
                      className={`rounded-full px-2 py-0.5 text-xs ${STATUS_STYLE[d.status]}`}
                    >
                      {d.status}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-muted-foreground">
                    {(d.metadata?.chunk_count as number | undefined) ?? "—"}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <button
                      type="button"
                      disabled={pending}
                      onClick={() => {
                        if (!confirm(`Delete "${d.title}"?`)) return;
                        start(() => {
                          void deleteDocumentAction(propertyId, d.id).then(() =>
                            router.refresh(),
                          );
                        });
                      }}
                      className="text-xs text-destructive hover:underline disabled:opacity-50"
                    >
                      delete
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
    </>
  );
}
