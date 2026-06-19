import { useRef, useState } from "react";
import FormulaRenderer from "./FormulaRenderer";
import LatexToolbar from "./LatexToolbar";

export default function AnswerEditor({
  value,
  onChange,
  onSubmit,
  loading,
  placeholder = "Введите ответ..."
}: {
  value: string;
  onChange: (value: string) => void;
  onSubmit: () => void;
  loading: boolean;
  placeholder?: string;
}) {
  const [view, setView] = useState<"edit" | "preview">("edit");
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);

  return (
    <div className="answer-editor">
      <div className="editor-tabs" role="tablist" aria-label="Режим ответа">
        <button
          type="button"
          className={view === "edit" ? "tab-button active" : "tab-button"}
          onClick={() => setView("edit")}
          aria-selected={view === "edit"}
        >
          Редактор
        </button>
        <button
          type="button"
          className={view === "preview" ? "tab-button active" : "tab-button"}
          onClick={() => setView("preview")}
          aria-selected={view === "preview"}
        >
          Предпросмотр
        </button>
      </div>
      <LatexToolbar value={value} onChange={onChange} textareaRef={textareaRef} onInsert={() => setView("edit")} />
      {view === "edit" ? (
        <textarea ref={textareaRef} value={value} onChange={(event) => onChange(event.target.value)} placeholder={placeholder} rows={10} />
      ) : (
        <div className="answer-preview">
          {value.trim() ? <FormulaRenderer text={value} /> : <span className="empty">Здесь появится предпросмотр ответа.</span>}
        </div>
      )}
      <button disabled={loading || !value.trim()} onClick={onSubmit}>
        {loading ? "Проверка..." : "Проверить ответ"}
      </button>
    </div>
  );
}
