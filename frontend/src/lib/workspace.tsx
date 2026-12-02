import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react';
import { getWorkspace, updateWorkspace } from '../api/workspace';
import type { Currency, Workspace, WorkspaceUpdate } from '../api/types';
import { DEFAULT_CURRENCY } from '../config';

interface WorkspaceContextValue {
  /** The loaded workspace row, or null until the first request settles. */
  workspace: Workspace | null;
  /** Active currency; the app default until the workspace loads. */
  currency: Currency;
  loading: boolean;
  error: Error | null;
  reload: () => void;
  /** Persists a partial workspace update and swaps in the server response. */
  save: (patch: WorkspaceUpdate) => Promise<void>;
  /** One-click USD/IDR toggle used by Settings. */
  setCurrency: (currency: Currency) => Promise<void>;
}

const FALLBACK: WorkspaceContextValue = {
  workspace: null,
  currency: DEFAULT_CURRENCY as Currency,
  loading: false,
  error: null,
  reload: () => {},
  save: () => Promise.resolve(),
  setCurrency: () => Promise.resolve(),
};

const WorkspaceContext = createContext<WorkspaceContextValue>(FALLBACK);

/** The workspace settings for the shell; safe to call without the provider. */
export function useWorkspace(): WorkspaceContextValue {
  return useContext(WorkspaceContext);
}

export function WorkspaceProvider({ children }: { children: ReactNode }) {
  const [workspace, setWorkspace] = useState<Workspace | null>(null);
  const [error, setError] = useState<Error | null>(null);
  const [loading, setLoading] = useState(true);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    getWorkspace(controller.signal).then(
      (data) => {
        if (controller.signal.aborted) return;
        setWorkspace(data);
        setError(null);
        setLoading(false);
      },
      (err: unknown) => {
        if (controller.signal.aborted) return;
        setError(err instanceof Error ? err : new Error(String(err)));
        setLoading(false);
      },
    );
    return () => controller.abort();
  }, [attempt]);

  const reload = useCallback(() => setAttempt((n) => n + 1), []);

  const save = useCallback(async (patch: WorkspaceUpdate) => {
    const updated = await updateWorkspace(patch);
    setWorkspace(updated);
  }, []);

  const setCurrency = useCallback((currency: Currency) => save({ currency }), [save]);

  const value = useMemo<WorkspaceContextValue>(
    () => ({
      workspace,
      currency: workspace?.currency ?? (DEFAULT_CURRENCY as Currency),
      loading,
      error,
      reload,
      save,
      setCurrency,
    }),
    [workspace, loading, error, reload, save, setCurrency],
  );

  return <WorkspaceContext.Provider value={value}>{children}</WorkspaceContext.Provider>;
}
