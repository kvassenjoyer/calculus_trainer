import { useEffect, useMemo, useState } from "react";
import { type TestQuestion, generateTests, getDomains } from "../api/client";
import FormulaRenderer from "../components/FormulaRenderer";
import SourceRefs from "../components/SourceRefs";

export default function TestsPage() {
  const [domains, setDomains] = useState<{ domain: string; tasks: number }[]>([]);
  const [domain, setDomain] = useState("Случайная тема");
  const [difficulty, setDifficulty] = useState("средне");
  const [count, setCount] = useState(5);
  const [questions, setQuestions] = useState<TestQuestion[]>([]);
  const [selected, setSelected] = useState<Record<number, string>>({});
  const [answered, setAnswered] = useState<Record<number, boolean>>({});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    getDomains().then(setDomains).catch((err) => setError(err.message));
  }, []);

  const answeredCount = useMemo(() => Object.values(answered).filter(Boolean).length, [answered]);
  const correctCount = useMemo(
    () => questions.filter((question, index) => answered[index] && selected[index] === question.correct_option_id).length,
    [answered, questions, selected]
  );

  async function createQuestions() {
    setLoading(true);
    setError("");
    setAnswered({});
    setSelected({});
    setQuestions([]);
    try {
      const data = await generateTests(domain, difficulty, count);
      setQuestions(data.questions);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось сгенерировать тест");
    } finally {
      setLoading(false);
    }
  }

  function answerQuestion(index: number) {
    setAnswered((prev) => ({ ...prev, [index]: true }));
  }

  function answerAllReady() {
    const next: Record<number, boolean> = {};
    questions.forEach((_, index) => {
      if (selected[index]) {
        next[index] = true;
      }
    });
    setAnswered((prev) => ({ ...prev, ...next }));
  }

  return (
    <div className="page narrow">
      <h1>Тесты</h1>
      <div className="controls-row">
        <label>
          Раздел
          <select value={domain} onChange={(event) => setDomain(event.target.value)}>
            <option>Случайная тема</option>
            {domains.map((item) => (
              <option key={item.domain}>{item.domain}</option>
            ))}
          </select>
        </label>
        <label>
          Сложность
          <select value={difficulty} onChange={(event) => setDifficulty(event.target.value)}>
            <option>легко</option>
            <option>средне</option>
            <option>сложно</option>
          </select>
        </label>
        <label>
          Количество
          <select value={count} onChange={(event) => setCount(Number(event.target.value))}>
            <option value={5}>5 вопросов</option>
            <option value={10}>10 вопросов</option>
            <option value={20}>20 вопросов</option>
          </select>
        </label>
        <button onClick={createQuestions} disabled={loading}>
          {loading ? `Генерация ${count} вопросов...` : "Сгенерировать тест"}
        </button>
      </div>

      {loading ? (
        <div className="notice">
          Вопросы генерируются параллельно пачками по 5. Обычно это заметно быстрее, чем ждать их по одному.
        </div>
      ) : null}

      {error ? <div className="error">{error}</div> : null}

      {questions.length ? (
        <section className="test-summary">
          <strong>
            Ответов: {answeredCount}/{questions.length}
          </strong>
          <span>
            Верно: {correctCount}/{answeredCount || 0}
          </span>
          <button className="secondary" onClick={answerAllReady} disabled={!Object.keys(selected).length}>
            Проверить выбранные
          </button>
        </section>
      ) : null}

      <div className="test-list">
        {questions.map((question, index) => {
          const userChoice = selected[index] || "";
          const isAnswered = Boolean(answered[index]);
          const isCorrect = isAnswered && userChoice === question.correct_option_id;

          return (
            <section className="task-card test-card" key={`${question.question}-${index}`}>
              <div className="meta">
                <span>Вопрос {index + 1} из {questions.length}</span>
                <span>{question.domain}</span>
              </div>
              <h3>
                <FormulaRenderer text={question.question} />
              </h3>
              <div className="options">
                {question.options.map((option) => {
                  const correct = isAnswered && option.id === question.correct_option_id;
                  const wrongSelected = isAnswered && option.id === userChoice && option.id !== question.correct_option_id;
                  return (
                    <label
                      key={option.id}
                      className={correct ? "option correct" : wrongSelected ? "option wrong" : "option"}
                    >
                      <input
                        type="radio"
                        name={`test-${index}`}
                        value={option.id}
                        checked={userChoice === option.id}
                        disabled={isAnswered}
                        onChange={(event) => setSelected((prev) => ({ ...prev, [index]: event.target.value }))}
                      />
                      <span className="option-content">
                        <span className="option-id">{option.id}.</span>
                        <FormulaRenderer text={option.text} />
                      </span>
                    </label>
                  );
                })}
              </div>
              <button disabled={!userChoice || isAnswered} onClick={() => answerQuestion(index)}>
                Ответить
              </button>
              {isAnswered ? (
                <div className={isCorrect ? "notice success" : "notice fail"}>
                  {isCorrect ? "Правильно." : `Неправильно. Правильный вариант: ${question.correct_option_id}.`}
                  <FormulaRenderer text={question.explanation} />
                  <SourceRefs refs={question.source_refs} />
                </div>
              ) : null}
            </section>
          );
        })}
      </div>
    </div>
  );
}
