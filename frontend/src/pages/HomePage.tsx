import { useEffect, useState } from "react";
import { type IndexFile, type IndexStatus, getIndexFiles, getIndexStatus, rebuildIndex, rebuildIndexFile } from "../api/client";
import ModeCard from "../components/ModeCard";

export default function HomePage() {
  const [status, setStatus] = useState<IndexStatus>();
  const [files, setFiles] = useState<IndexFile[]>([]);
  const [selectedFile, setSelectedFile] = useState("");
  const [loading, setLoading] = useState(false);
  const [fileLoading, setFileLoading] = useState(false);
  const [error, setError] = useState("");
  const progress = status?.progress;
  const selectedFileInfo = files.find((file) => file.file_name === selectedFile);
  const busy = loading || fileLoading;
  const showProgress = Boolean(progress && (busy || progress.running || progress.phase === "done" || progress.phase === "error"));
  const progressPercent = Math.max(0, Math.min(100, progress?.percent || 0));

  const loadFiles = () =>
    getIndexFiles()
      .then((items) => {
        setFiles(items);
        setSelectedFile((current) => current || items[0]?.file_name || "");
      })
      .catch((err) => setError(err.message));

  const load = () =>
    getIndexStatus()
      .then((data) => {
        setStatus(data);
        if (data.progress?.running || data.progress?.phase === "done") {
          setError("");
        }
      })
      .catch((err) => setError(err.message));
  useEffect(() => {
    load();
    loadFiles();
  }, []);

  useEffect(() => {
    if (!busy && !progress?.running) return;
    const timer = window.setInterval(() => {
      load();
      loadFiles();
    }, 1000);
    return () => window.clearInterval(timer);
  }, [busy, progress?.running]);

  async function rebuild() {
    if (!window.confirm("Переиндексировать все файлы? Это может занять много времени, особенно для сканов учебников и задачников. Если вы добавили 1-2 новых файла в базу данных, то лучше использовать пофайловую индексацию.")) return;
    setLoading(true);
    setError("");
    try {
      setStatus(await rebuildIndex());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось перестроить индекс");
    } finally {
      setLoading(false);
      loadFiles();
    }
  }

  async function rebuildFile() {
    if (!selectedFile) return;
    setFileLoading(true);
    setError("");
    try {
      setStatus(await rebuildIndexFile(selectedFile));
      await loadFiles();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Не удалось переиндексировать файл");
    } finally {
      setFileLoading(false);
    }
  }

  return (
    <div className="page">

      <section className="intro">
        <h1>Математический анализ: подготовка к экзамену</h1>
        <p>Локальный тренажер по экзаменационным вопросам и учебникам.</p>
        <p>AI-проверка использует только найденные фрагменты из ваших PDF-материалов.</p>
      </section>

      <section className="mode-grid">
        <ModeCard title="Теория" text="Экзаменационные вопросы, свободный ответ и AI-разбор." href="#/theory" />
        <ModeCard title="Тесты" text="AI генерирует вопрос с 4 вариантами и одним правильным." href="#/tests" />
        <ModeCard title="Собеседование" text="Последовательные вопросы с адаптацией к качеству ответа." href="#/interview" />
      </section>

      <section className="status-panel">
        <div>
          <h2>Индекс всех материалов</h2>
          <p>
            {status?.indexed ? "Материалы проиндексированы." : "Материалы еще не проиндексированы."}
            {status ? ` Источников: ${status.sources}, чанков: ${status.chunks}, заданий: ${status.tasks}.` : ""}
          </p>
          {showProgress ? (
            <div className="index-progress" aria-live="polite">
              <div className="progress-header">
                <strong>{progressPercent}%</strong>
                <span>
                  {progress?.processed_pages || 0}/{progress?.total_pages || 0} стр.
                  {progress?.sources_total ? `, файлов: ${progress.sources_done}/${progress.sources_total}` : ""}
                </span>
              </div>
              <div className="progress-track" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={progressPercent}>
                <div className="progress-fill" style={{ width: `${progressPercent}%` }} />
              </div>
              <p className="progress-message">{progress?.message || "Индексация..."}</p>
              {progress && (progress.chunks || progress.tasks) ? (
                <p className="progress-details">
                  Чанков: {progress.chunks}, заданий: {progress.tasks}
                </p>
              ) : null}
            </div>
          ) : null}
          {error ? <div className="error">{error}</div> : null}
        </div>
        <button onClick={rebuild} disabled={busy}>
          {loading ? "Индексация..." : "Перестроить индекс материалов"}
        </button>
      </section>

      <section className="file-index-panel">
        <div>
          <h2>Пофайловая индексация</h2>
          <p>Выберите PDF из `data/raw`, чтобы обновить только его чанки и связанные задания.</p>
          <label>
            Файл
            <select value={selectedFile} onChange={(event) => setSelectedFile(event.target.value)} disabled={busy || !files.length}>
              {files.map((file) => (
                <option key={file.file_name} value={file.file_name}>
                  {file.file_name}
                </option>
              ))}
            </select>
          </label>
          {selectedFileInfo ? (
            <div className="file-index-meta">
              <span>{selectedFileInfo.indexed ? "В индексе" : "Еще не индексировался"}</span>
              <span>Чанков: {selectedFileInfo.chunks}</span>
              {selectedFileInfo.page_count ? <span>Страниц: {selectedFileInfo.page_count}</span> : null}
            </div>
          ) : null}
        </div>
        <button onClick={rebuildFile} disabled={busy || !selectedFile}>
          {fileLoading ? "Индексация файла..." : "Переиндексировать файл"}
        </button>
      </section>

    </div>
  );
}
