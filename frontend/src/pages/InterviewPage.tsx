import { useEffect, useRef, useState } from "react";
import { type InterviewItem, answerInterview, finishInterview, getDomains, startInterview } from "../api/client";
import EvaluationCard from "../components/EvaluationCard";
import FormulaRenderer from "../components/FormulaRenderer";
import LatexToolbar from "../components/LatexToolbar";

const strategyLabels: Record<string, string> = {
  clarify: "Уточнить ответ",
  ask_simpler: "Спросить проще",
  go_deeper: "Углубиться в тему",
  adjacent_topic: "Перейти к соседней теме",
  next_topic: "Перейти к следующей теме"
};

export default function InterviewPage() {
  const [domains, setDomains] = useState<{ domain: string; tasks: number }[]>([]);
  const [domain, setDomain] = useState("Случайная тема");
  const [interviewId, setInterviewId] = useState<number>();
  const [history, setHistory] = useState<InterviewItem[]>([]);
  const [answer, setAnswer] = useState("");
  const [answerView, setAnswerView] = useState<"edit" | "preview">("edit");
  const [report, setReport] = useState<Record<string, unknown>>();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);

  useEffect(() => {
    getDomains().then(setDomains).catch((err) => setError(err.message));
  }, []);

  async function start() {
    setLoading(true);
    setError("");
    setReport(undefined);
    try {
      const data = await startInterview(domain);
      setInterviewId(data.id);
      setHistory(data.history);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось начать собеседование");
    } finally {
      setLoading(false);
    }
  }

  async function send() {
    if (!interviewId) return;
    setLoading(true);
    setError("");
    try {
      const data = await answerInterview(interviewId, answer);
      setHistory(data.history);
      setAnswer("");
      setAnswerView("edit");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось отправить ответ");
    } finally {
      setLoading(false);
    }
  }

  async function finish() {
    if (!interviewId) return;
    setLoading(true);
    try {
      const data = await finishInterview(interviewId);
      setReport(data.report);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось завершить собеседование");
    } finally {
      setLoading(false);
    }
  }

  const lastEvaluation = [...history].reverse().find((item) => item.score !== undefined);

  return (
    <div className="page narrow">
      <h1>Собеседование</h1>
      <div className="controls-row">
        <label>
          Стартовый раздел
          <select value={domain} onChange={(event) => setDomain(event.target.value)} disabled={Boolean(interviewId)}>
            <option>Случайная тема</option>
            {domains.map((item) => (
              <option key={item.domain}>{item.domain}</option>
            ))}
          </select>
        </label>
        <button onClick={start} disabled={loading || Boolean(interviewId)}>
          Начать собеседование
        </button>
      </div>
      {error ? <div className="error">{error}</div> : null}
      <section className="chat">
        {history.map((item, index) => (
          <div key={index} className={`message ${item.role}`}>
            <FormulaRenderer text={item.role === "assistant" ? item.next_question || item.question || "" : item.answer || ""} />
            {item.role === "assistant" && item.next_strategy ? (
              <span className="strategy-badge">Стратегия: {strategyLabels[item.next_strategy] || item.next_strategy}</span>
            ) : null}
            {item.score !== undefined ? <small>Оценка предыдущего ответа: {item.score}/100</small> : null}
          </div>
        ))}
      </section>
      {interviewId && !report ? (
        <div className="answer-editor">
          <div className="editor-tabs" role="tablist" aria-label="Режим ответа">
            <button
              type="button"
              className={answerView === "edit" ? "tab-button active" : "tab-button"}
              onClick={() => setAnswerView("edit")}
              aria-selected={answerView === "edit"}
            >
              Редактор
            </button>
            <button
              type="button"
              className={answerView === "preview" ? "tab-button active" : "tab-button"}
              onClick={() => setAnswerView("preview")}
              aria-selected={answerView === "preview"}
            >
              Предпросмотр
            </button>
          </div>
          <LatexToolbar value={answer} onChange={setAnswer} textareaRef={textareaRef} onInsert={() => setAnswerView("edit")} />
          {answerView === "edit" ? (
            <textarea ref={textareaRef} rows={6} value={answer} onChange={(event) => setAnswer(event.target.value)} placeholder="Введите ответ на вопрос..." />
          ) : (
            <div className="answer-preview interview-answer-preview">
              {answer.trim() ? <FormulaRenderer text={answer} /> : <span className="empty">Здесь появится предпросмотр ответа.</span>}
            </div>
          )}
          <div className="controls-row">
            <button disabled={loading || !answer.trim()} onClick={send}>
              Отправить ответ
            </button>
            <button className="secondary" disabled={loading} onClick={finish}>
              Завершить собеседование
            </button>
          </div>
        </div>
      ) : null}
      {lastEvaluation ? (
        <EvaluationCard
          result={{
            score: lastEvaluation.score || 0,
            strengths: lastEvaluation.strengths || [],
            weaknesses: lastEvaluation.weaknesses || [],
            reference_answer: lastEvaluation.reference_answer || "",
            source_refs: lastEvaluation.source_refs || []
          }}
        />
      ) : null}
      {report ? (
        <section className="result-card">
          <h3>Итоговый отчет</h3>
          <pre>{JSON.stringify(report, null, 2)}</pre>
        </section>
      ) : null}
    </div>
  );
}
