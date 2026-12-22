/**
 * CSOAI Platform - tRPC Client Configuration
 *
 * Type-safe API client for communicating with the CSOAI backend.
 *
 * The tRPC backend is not deployed with the public site: GET /api/trpc/* answers 404 on councilof.ai.
 * Pages that still call it (compliance, regulator, recommendations, knowledge-base and other dashboard pages)
 * therefore fired a failing request on every load and logged a console error. The client now sends requests
 * only when a backend is configured (VITE_TRPC_URL, or VITE_API_BASE + "/api/trpc", the same switch the
 * other backend-backed pages use). Without one, every call fails at once with a clear message and no network
 * request, and the pages render their empty states as before.
 */

import { createTRPCReact } from '@trpc/react-query';
import { httpBatchLink, TRPCClientError, type TRPCLink } from '@trpc/client';
import { observable } from '@trpc/server/observable';
import type { AppRouter } from '../../../server/routers';

// Create tRPC React hooks
export const trpc = createTRPCReact<AppRouter>();

const env = ((import.meta as any).env || {}) as Record<string, string | undefined>;

/** The backend URL, or null when no backend is configured for this build. */
export function trpcUrl(e: Record<string, string | undefined> = env): string | null {
  if (e.VITE_TRPC_URL) return e.VITE_TRPC_URL;
  if (e.VITE_API_BASE) return e.VITE_API_BASE.replace(/\/+$/, '') + '/api/trpc';
  return null;
}

/** Terminating link used when no backend is configured: fails every operation without a network request. */
export const offlineLink: TRPCLink<AppRouter> = () => ({ op }) =>
  observable((observer) => {
    observer.error(
      TRPCClientError.from(new Error(`backend not deployed on this site (${op.path} was not sent)`)) as any,
    );
  });

// Create tRPC client
export function createTRPCClient() {
  const url = trpcUrl();
  return trpc.createClient({
    links: url
      ? [
          httpBatchLink({
            url,
            headers() {
              const token = localStorage.getItem('csoai_token');
              return token ? { Authorization: `Bearer ${token}` } : {};
            },
          }),
        ]
      : [offlineLink],
  });
}
