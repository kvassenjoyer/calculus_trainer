import { useEffect, useMemo, useState } from "react";
import {
  type Evaluation,
  type Mode,
  type Task,
  evaluateAnswer,
  generateTask,
  getDomains,
  getTasks
} from "../api/client";
import AnswerEditor from "../components/AnswerEditor";
import EvaluationCard from "../components/EvaluationCard";
import TaskCard from "../components/TaskCard";

const labels: Record<Mode, { title: string; generate: string; placeholder: string }> = {
  theory: {
    title: "Теория",
    generate: "Сгенерировать похожий вопрос",
    placeholder: "Напишите развернутый ответ: определения, формулировки, условия теорем и основные идеи доказательства..."
  }
};

export default function PracticePage({ mode }: { mode: Mode }) {
  const [domains, setDomains] = useState<{ domain: string; tasks: number }[]>([]);
  const [domain, setDomain] = useState("");
  const [tasks, setTasks] = useState<Task[]>([]);
  const [selectedId, setSelectedId] = useState<number>();
  const [answer, setAnswer] = useState("");
  const [result, setResult] = useState<Evaluation>();
  const [loading, setLoading] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState("");

  const selected = useMemo(() => tasks.find((task) => task.id === selectedId), [tasks, selectedId]);

  useEffect(() => {
    getDomains()
      .then((items) => {
        setDomains(items);
        setDomain(items[0]?.domain || "");
      })
      .catch((err) => setError(err.message));
  }, []);

  useEffect(() => {
    getTasks(mode, domain || undefined)
      .then((items) => {
        setTasks(items);
        setSelectedId(items[0]?.id);
        setResult(undefined);
        setAnswer("");
      })
      .catch((err) => setError(err.message));
  }, [mode, domain]);

  async function check() {
    if (!selected) return;
    setLoading(true);
    setError("");
    try {
      setResult(
        await evaluateAnswer({
          mode,
          task_id: selected.id,
          domain: selected.domain,
          prompt: selected.prompt,
          user_answer: answer
        })
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось проверить ответ");
    } finally {
      setLoading(false);
    }
  }

  async function generate() {
    setGenerating(true);
    setError("");
    try {
      const task = await generateTask(mode, selected?.domain || domain || "Случайная тема", selected?.id, selected?.prompt);
      setTasks((prev) => [task, ...prev]);
      setSelectedId(task.id);
      setAnswer("");
      setResult(undefined);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось сгенерировать задание");
    } finally {
      setGenerating(false);
    }
  }

  return (
    <div className="page practice-layout">
      <aside className="sidebar">
        <h2>{labels[mode].title}</h2>
        <label>
          Раздел билета
          <select value={domain} onChange={(event) => setDomain(event.target.value)}>
            {domains.map((item) => (
              <option key={item.domain} value={item.domain}>
                {item.domain}
              </option>
            ))}
          </select>
        </label>
        <label>
          Задание
          <select value={selectedId || ""} onChange={(event) => setSelectedId(Number(event.target.value))}>
            {tasks.map((task) => (
              <option key={task.id} value={task.id}>
                {task.title}
              </option>
            ))}
          </select>
        </label>
        <button onClick={generate} disabled={generating}>
          {generating ? "Генерация..." : labels[mode].generate}
        </button>
      </aside>

      <section className="work-area">
        {error ? <div className="error">{error}</div> : null}
        <TaskCard task={selected} />
        <AnswerEditor value={answer} onChange={setAnswer} onSubmit={check} loading={loading} placeholder={labels[mode].placeholder} />
        <EvaluationCard result={result} />
      </section>
    </div>
  );
}

