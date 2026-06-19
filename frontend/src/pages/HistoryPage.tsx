import { useEffect, useState } from "react";
import { type HistoryItem, clearHistory, getHistory } from "../api/client";
import EvaluationCard from "../components/EvaluationCard";

export default function HistoryPage() {
  const [items, setItems] = useState<HistoryItem[]>([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    getHistory().then(setItems).catch((err) => setError(err.message));
  }, []);

  async function clear() {
    if (!window.confirm("Очистить всю историю попыток, собеседований и генераций? История удалится безвозвратно.")) return;
    setLoading(true);
    setError("");
    try {
      await clearHistory();
      setItems([]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось очистить историю");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="page">
      <div className="page-heading">
        <h1>История попыток</h1>
        <button className="danger-button" onClick={clear} disabled={loading || !items.length}>
          {loading ? "Очистка..." : "Очистить историю"}
        </button>
      </div>
      {error ? <div className="error">{error}</div> : null}
      {!items.length ? <div className="empty">История пока пуста.</div> : null}
      <div className="history-list">
        {items.map((item) => (
          <details key={item.id} className="history-item">
            <summary>
              <span>{new Date(item.created_at).toLocaleString("ru-RU")}</span>
              <b>{item.mode}</b>
              <span>{item.domain}</span>
              <span>{item.score ?? "без оценки"}/100</span>
            </summary>
            <h4>Задание</h4>
            <p>{item.prompt}</p>
            <h4>Ответ</h4>
            <p>{item.user_answer}</p>
            {item.result ? <EvaluationCard result={item.result} /> : null}
          </details>
        ))}
      </div>
    </div>
  );
}

