"use client";

/**
 * Close button shown only in embedded mode. The widget owns the panel, so the
 * page asks the parent to close rather than trying to hide itself.
 */
export function EmbedCloseButton() {
  return (
    <button
      type="button"
      aria-label="Close chat"
      onClick={() => {
        // targetOrigin "*" is safe here: the payload carries no secrets, and the
        // widget verifies the sender's origin before acting on it.
        window.parent?.postMessage({ type: "ai-concierge:close" }, "*");
      }}
      className="rounded-md p-1.5 text-muted-foreground hover:bg-secondary hover:text-foreground focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2"
    >
      <svg
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        className="h-5 w-5"
        aria-hidden="true"
      >
        <path d="M18 6 6 18M6 6l12 12" />
      </svg>
    </button>
  );
}
