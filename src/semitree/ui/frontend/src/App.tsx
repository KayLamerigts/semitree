import { useState } from "react";
import { CouplesTable } from "./components/CouplesTable";
import { CoupleDetail } from "./components/CoupleDetail";
import { LoadingSpinner } from "./components/LoadingSpinner";
import { useCouples, useCoupleDetail } from "./hooks/useCouples";
import { addSourceByUrl } from "./api/client";

export function App() {
  const [selectedCoupleId, setSelectedCoupleId] = useState<string | null>(null);
  const { couples, loading: couplesLoading, error: couplesError, refresh: refreshCouples } = useCouples();
  const { couple, loading: coupleLoading, error: coupleError, refresh: refreshCouple } = useCoupleDetail(selectedCoupleId);

  const handleAddUrl = async (coupleId: string, slot: string, url: string) => {
    const response = await addSourceByUrl({ url, couple_id: coupleId, slot });
    if (response.success) {
      refreshCouple(true);  // silent refresh to keep current view
      refreshCouples();
    } else {
      alert(`Failed to add source: ${response.message}`);
    }
  };

  return (
    <div className="app">
      {!selectedCoupleId && (
        <header className="app-header">
          <h1>Semitree</h1>
          <p>Semi-automated family tree source verification</p>
        </header>
      )}

      <main className="app-main">
        {couplesError && (
          <div className="error">Error loading couples: {couplesError}</div>
        )}

        {!selectedCoupleId && (
          <>
            {couplesLoading ? (
              <LoadingSpinner />
            ) : (
              <CouplesTable
                couples={couples}
                onSelectCouple={setSelectedCoupleId}
              />
            )}
          </>
        )}

        {selectedCoupleId && (
          <>
            {coupleLoading ? (
              <LoadingSpinner />
            ) : coupleError ? (
              <div className="error">
                Error loading couple: {coupleError}
                <button onClick={() => setSelectedCoupleId(null)}>
                  Back to list
                </button>
              </div>
            ) : couple ? (
              <CoupleDetail
                couple={couple}
                onBack={() => setSelectedCoupleId(null)}
                onAddUrl={handleAddUrl}
              />
            ) : null}
          </>
        )}
      </main>

      <style>{`
        .app {
          font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
          max-width: 1200px;
          margin: 0 auto;
          padding: 20px;
        }
        .app-header {
          text-align: center;
          margin-bottom: 40px;
        }
        .app-header h1 {
          margin: 0;
          color: #2c3e50;
        }
        .app-header p {
          color: #7f8c8d;
          margin-top: 8px;
        }
        .error {
          background: #fee;
          color: #c00;
          padding: 16px;
          border-radius: 4px;
          margin-bottom: 20px;
        }
        .error button {
          margin-left: 16px;
        }
      `}</style>
    </div>
  );
}
