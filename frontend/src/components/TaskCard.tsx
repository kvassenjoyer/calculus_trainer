import type { Task } from "../api/client";
import FormulaRenderer from "./FormulaRenderer";

export default function TaskCard({ task }: { task?: Task }) {
  if (!task) {
    return <div className="empty">Выберите задание из списка или сгенерируйте новое.</div>;
  }
  return (
    <section className="task-card">
      <div className="meta">
        <span>{task.domain}</span>
        {task.source_file ? <span>{task.source_file}{task.source_page ? `, стр. ${task.source_page}` : ""}</span> : <span>AI-задание</span>}
      </div>
      <h3>{"\u0417\u0430\u0434\u0430\u043d\u0438\u0435:"}</h3>
      <FormulaRenderer text={task.prompt} />
    </section>
  );
}
