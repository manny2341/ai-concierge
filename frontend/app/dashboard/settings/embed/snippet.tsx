"use client";

import { useState } from "react";

/** Copy-to-clipboard block. The snippet is the product's install step, so it
 *  has to be trivially copyable rather than something to retype. */
export function Snippet({ code }: { code: string }) {
  const [copied, setCopied] = useState(false);

  return (
    <div className="relative">
      <pre className="overflow-x-auto rounded-lg border border-border bg-secondary/40 p-4 text-xs leading-relaxed">
        <code>{code}</code>
      </pre>
      <button
        type="button"
        onClick={() => {
          navigator.clipboard?.writeText(code).then(
            () => {
              setCopied(true);
              setTimeout(() => setCopied(false), 2000);
            },
            () => setCopied(false),
          );
        }}
        className="absolute right-2 top-2 rounded-md border border-border bg-background px-2 py-1 text-xs hover:bg-secondary"
      >
        {copied ? "Copied" : "Copy"}
      </button>
    </div>
  );
}
