import { useState, useEffect, useCallback, useRef } from "react";
import type { JobStatus } from "../types";
import { getJobStatus } from "../api/client";

const POLL_INTERVAL = 2000; // 2 seconds

export function useJob(jobId: string | null) {
  const [job, setJob] = useState<JobStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const intervalRef = useRef<number | null>(null);

  const stopPolling = useCallback(() => {
    if (intervalRef.current !== null) {
      window.clearInterval(intervalRef.current);
      intervalRef.current = null;
    }
  }, []);

  const poll = useCallback(async () => {
    if (!jobId) return;

    try {
      const status = await getJobStatus(jobId);
      setJob(status);

      // Stop polling if job is done or errored
      if (status.status === "done" || status.status === "error") {
        stopPolling();
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unknown error");
      stopPolling();
    }
  }, [jobId, stopPolling]);

  useEffect(() => {
    if (!jobId) {
      setJob(null);
      return;
    }

    // Initial fetch
    poll();

    // Start polling
    intervalRef.current = window.setInterval(poll, POLL_INTERVAL);

    return () => {
      stopPolling();
    };
  }, [jobId, poll, stopPolling]);

  return { job, error, stopPolling };
}
