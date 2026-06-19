import type { Evaluation } from "../api/client";
import FormulaRenderer from "./FormulaRenderer";
import SourceRefs from "./SourceRefs";

function scoreClass(score: number) {
  if (score < 40) return "score bad";
  if (score < 70) return "score warn";
  if (score < 90) return "score good";
  return "score excellent";
}

export default function EvaluationCard({ result }: { result?: Evaluation }) {
  if (!result) return null;
  return (
    <section className="result-card">
      <div className={scoreClass(result.score)}>Оценка: {result.score}/100</div>
      <div className="columns">
        <div>
          <h4>Плюсы</h4>
          <ul>{(result.strengths || []).map((item, index) => <li key={index}><FormulaRenderer text={item} /></li>)}</ul>
        </div>
        <div>
          <h4>Минусы</h4>
          <ul>{(result.weaknesses || []).map((item, index) => <li key={index}><FormulaRenderer text={item} /></li>)}</ul>
        </div>
      </div>
      <h4>Как ответить лучше</h4>
      <FormulaRenderer text={result.reference_answer} />
      {result.unstructured && result.raw_response ? (
        <details className="raw-ai-response">
          <summary>Показать технический сырой ответ AI</summary>
          <pre>{result.raw_response}</pre>
        </details>
      ) : null}
      <SourceRefs refs={result.source_refs} />
    </section>
  );
}
