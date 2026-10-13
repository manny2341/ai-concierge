import type { NextConfig } from "next";
import { withSentryConfig } from "@sentry/nextjs/config";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  // A stray package.json above the repo makes Next infer the wrong workspace
  // root, which widens build file tracing. Pin it to this app.
  outputFileTracingRoot: __dirname,
  images: {
    remotePatterns: [
      { protocol: "https", hostname: "*.r2.cloudflarestorage.com" },
      { protocol: "https", hostname: "*.r2.dev" },
    ],
  },
  async headers() {
    return [
      {
        // Default: nothing may frame us. The dashboard carries an authenticated
        // session, so an attacker framing it could overlay their own UI and
        // harvest clicks. This was previously unset, meaning any site could.
        //
        // The embeddable routes are excluded here rather than overridden below:
        // Next applies the last matching rule, which would leave an *empty*
        // X-Frame-Options, and browsers disagree on whether an invalid value is
        // ignored or treated as DENY. Not sending it is the only unambiguous
        // way to permit framing.
        source: "/((?!c/|widget\\.js).*)",
        headers: [
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Content-Security-Policy", value: "frame-ancestors 'none'" },
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
        ],
      },
      {
        // The public chat is the one thing meant to be embedded, on whatever
        // domain a tenant runs. X-Frame-Options has no allow-list syntax that
        // modern browsers honour, so it is removed here and frame-ancestors
        // (which supersedes it) does the work.
        source: "/c/:slug*",
        headers: [{ key: "Content-Security-Policy", value: "frame-ancestors *" }],
      },
      {
        // Long-lived but revalidated: tenants paste this URL once and we need
        // to be able to ship fixes without asking them to change anything.
        source: "/widget.js",
        headers: [
          { key: "Content-Type", value: "application/javascript; charset=utf-8" },
          { key: "Cache-Control", value: "public, max-age=300, must-revalidate" },
          { key: "Access-Control-Allow-Origin", value: "*" },
        ],
      },
    ];
  },

  async rewrites() {
    const backend = process.env.BACKEND_URL ?? "http://localhost:8000";
    return [
      {
        source: "/api/v1/:path*",
        destination: `${backend}/api/v1/:path*`,
      },
    ];
  },
};

export default withSentryConfig(nextConfig, {
  // Source-map uploads activate once SENTRY_AUTH_TOKEN, SENTRY_ORG, and
  // SENTRY_PROJECT are present in Vercel. Runtime event delivery only needs
  // NEXT_PUBLIC_SENTRY_DSN.
  org: process.env.SENTRY_ORG,
  project: process.env.SENTRY_PROJECT,
  authToken: process.env.SENTRY_AUTH_TOKEN,
  silent: !process.env.SENTRY_AUTH_TOKEN,
  sourcemaps: {
    deleteSourcemapsAfterUpload: true,
  },
});
