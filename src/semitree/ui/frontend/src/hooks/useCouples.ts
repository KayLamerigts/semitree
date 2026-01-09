import { useState, useEffect, useCallback } from "react";
import type { CoupleListItem, CoupleDetailData } from "../types";
import { getCouples, getCouple } from "../api/client";

export function useCouples() {
  const [couples, setCouples] = useState<CoupleListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await getCouples();
      setCouples(data);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unknown error");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return { couples, loading, error, refresh };
}

export function useCoupleDetail(coupleId: string | null) {
  const [couple, setCouple] = useState<CoupleDetailData | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async (silent = false) => {
    if (!coupleId) {
      setCouple(null);
      return;
    }

    if (!silent) {
      setLoading(true);
    }
    setError(null);
    try {
      const data = await getCouple(coupleId);
      setCouple(data);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unknown error");
    } finally {
      setLoading(false);
    }
  }, [coupleId]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return { couple, loading, error, refresh };
}
