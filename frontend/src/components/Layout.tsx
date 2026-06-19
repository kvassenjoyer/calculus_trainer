import { type ReactNode, useEffect, useMemo, useRef, useState } from "react";

const nav = [
  ["#/", "Главная"],
  ["#/theory", "Теория"],
  ["#/tests", "Тесты"],
  ["#/interview", "Собеседование"],
  ["#/history", "История"]
];

const THEME_KEY = "calculus-trainer-theme";
const ACCENT_KEY = "calculus-trainer-accent";
const DEFAULT_ACCENT = "#1f5f99";

function clamp(value: number) {
  return Math.max(0, Math.min(255, value));
}

function shadeColor(hex: string, amount: number) {
  const normalized = normalizeHex(hex) || DEFAULT_ACCENT;
  const value = normalized.slice(1);
  const r = clamp(parseInt(value.slice(0, 2), 16) + amount);
  const g = clamp(parseInt(value.slice(2, 4), 16) + amount);
  const b = clamp(parseInt(value.slice(4, 6), 16) + amount);
  return `#${[r, g, b].map((part) => part.toString(16).padStart(2, "0")).join("")}`;
}

function normalizeHex(value: string) {
  const trimmed = value.trim();
  if (/^#[0-9a-f]{6}$/i.test(trimmed)) return trimmed;
  if (/^[0-9a-f]{6}$/i.test(trimmed)) return `#${trimmed}`;
  return "";
}

function useAppearance() {
  const prefersDark = window.matchMedia?.("(prefers-color-scheme: dark)").matches;
  const [theme, setTheme] = useState(() => localStorage.getItem(THEME_KEY) || (prefersDark ? "dark" : "light"));
  const [accent, setAccent] = useState(() => normalizeHex(localStorage.getItem(ACCENT_KEY) || "") || DEFAULT_ACCENT);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem(THEME_KEY, theme);
  }, [theme]);

  useEffect(() => {
    const normalized = normalizeHex(accent) || DEFAULT_ACCENT;
    document.documentElement.style.setProperty("--primary", normalized);
    document.documentElement.style.setProperty("--primary-2", shadeColor(normalized, theme === "dark" ? 34 : -32));
    document.documentElement.style.setProperty("--primary-soft", `${normalized}20`);
    localStorage.setItem(ACCENT_KEY, normalized);
  }, [accent, theme]);

  return { theme, setTheme, accent, setAccent };
}

export default function Layout({ children }: { children: ReactNode }) {
  const { theme, setTheme, accent, setAccent } = useAppearance();
  const [accentOpen, setAccentOpen] = useState(false);
  const [draftAccent, setDraftAccent] = useState(accent);
  const popoverRef = useRef<HTMLDivElement | null>(null);
  const isDark = theme === "dark";

  useEffect(() => {
    setDraftAccent(accent);
  }, [accent]);

  useEffect(() => {
    if (!accentOpen) return;
    const onPointerDown = (event: PointerEvent) => {
      if (popoverRef.current && !popoverRef.current.contains(event.target as Node)) {
        setAccentOpen(false);
      }
    };
    document.addEventListener("pointerdown", onPointerDown);
    return () => document.removeEventListener("pointerdown", onPointerDown);
  }, [accentOpen]);

  const validDraft = useMemo(() => normalizeHex(draftAccent), [draftAccent]);

  function applyAccent(value = draftAccent) {
    const normalized = normalizeHex(value);
    if (!normalized) return;
    setAccent(normalized);
  }

  return (
    <div>
      <header className="topbar">
        <a className="brand" href="#/">
          Математический анализ
        </a>
        <nav>
          {nav.map(([href, label]) => (
            <a key={href} href={href}>
              {label}
            </a>
          ))}
        </nav>
        <div className="appearance-controls">
          <button
            className="theme-toggle"
            type="button"
            aria-pressed={isDark}
            onClick={() => setTheme(isDark ? "light" : "dark")}
          >
            {isDark ? "Светлая тема" : "Темная тема"}
          </button>
          <div className="accent-control" ref={popoverRef}>
            <button
              className="accent-button"
              type="button"
              aria-expanded={accentOpen}
              onClick={() => setAccentOpen((open) => !open)}
            >
              <span className="accent-swatch" style={{ backgroundColor: accent }} />
              Акцент
            </button>
            {accentOpen ? (
              <div className="accent-popover" role="dialog" aria-label="Выбор акцентного цвета">
                <label>
                  Любой цвет
                  <input
                    className="color-picker"
                    type="color"
                    value={validDraft || accent}
                    onChange={(event) => {
                      setDraftAccent(event.target.value);
                      setAccent(event.target.value);
                    }}
                  />
                </label>
                <label>
                  HEX
                  <input
                    value={draftAccent}
                    onChange={(event) => setDraftAccent(event.target.value)}
                    onBlur={() => applyAccent()}
                    onKeyDown={(event) => {
                      if (event.key === "Enter") {
                        applyAccent();
                      }
                    }}
                    placeholder="#1f5f99"
                  />
                </label>
                <div className="accent-actions">
                  <button type="button" onClick={() => applyAccent()} disabled={!validDraft}>
                    Применить
                  </button>
                  <button
                    className="secondary"
                    type="button"
                    onClick={() => {
                      setAccent(DEFAULT_ACCENT);
                      setDraftAccent(DEFAULT_ACCENT);
                    }}
                  >
                    Сбросить
                  </button>
                </div>
              </div>
            ) : null}
          </div>
        </div>
      </header>
      <main className="container">{children}</main>
    </div>
  );
}
