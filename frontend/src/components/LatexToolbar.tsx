import { type RefObject, useState } from "react";

type Snippet = {
  label: string;
  title: string;
  before: string;
  after: string;
  cursorFromEnd?: number;
};

const snippets: Snippet[] = [
  { label: "\\( \\)", title: "Формула в строке", before: "\\(", after: "\\)" },
  { label: "\\[ \\]", title: "Отдельная формула", before: "\\[\n", after: "\n\\]" },

  { label: "a/b", title: "Дробь", before: "\\frac{", after: "}{}", cursorFromEnd: 1 },
  { label: "Σ", title: "Сумма", before: "\\sum_{n=1}^{\\infty} ", after: "" },
  { label: "∫", title: "Интеграл", before: "\\int_a^b ", after: "\\,dx" },
  { label: "lim", title: "Предел", before: "\\lim_{n \\to \\infty} ", after: "" },

  { label: "√", title: "Корень", before: "\\sqrt{", after: "}" },
  { label: "xₙ", title: "Нижний индекс", before: "_{", after: "}" },
  { label: "xⁿ", title: "Степень", before: "^{", after: "}" },

  { label: "|x|", title: "Модуль", before: "\\left|", after: "\\right|" },
  { label: "( )", title: "Круглые скобки", before: "\\left(", after: "\\right)" },
  { label: "{ }", title: "Фигурные скобки", before: "\\left\\{", after: "\\right\\}" },

  { label: "sin", title: "Синус", before: "\\sin ", after: "" },
  { label: "cos", title: "Косинус", before: "\\cos ", after: "" },
  { label: "tg", title: "Тангенс", before: "\\tan ", after: "" },
  { label: "ctg", title: "Котангенс", before: "\\cot ", after: "" },
  { label: "arcsin", title: "Арксинус", before: "\\arcsin ", after: "" },
  { label: "arccos", title: "Арккосинус", before: "\\arccos ", after: "" },
  { label: "arctg", title: "Арктангенс", before: "\\arctan ", after: "" },
  { label: "arcctg", title: "Арккотангенс", before: "\\operatorname{arcctg} ", after: "" },
  { label: "ln", title: "Натуральный логарифм", before: "\\ln ", after: "" },
  { label: "log", title: "Логарифм", before: "\\log ", after: "" },
  { label: "exp", title: "Экспонента", before: "\\exp ", after: "" },

  { label: "d/dx", title: "Производная по x", before: "\\frac{d}{dx}", after: "" },
  { label: "∂/∂x", title: "Частная производная по x", before: "\\frac{\\partial}{\\partial x}", after: "" },

  { label: "sup", title: "Супремум", before: "\\sup", after: "" },
  { label: "inf", title: "Инфимум", before: "\\inf", after: "" },
  { label: "max", title: "Максимум", before: "\\max", after: "" },
  { label: "min", title: "Минимум", before: "\\min", after: "" },

  { label: "∞", title: "Бесконечность", before: "\\infty", after: "" },
  { label: "→", title: "Стремится к", before: "\\to", after: "" },
  { label: "≤", title: "Меньше или равно", before: "\\le", after: "" },
  { label: "≥", title: "Больше или равно", before: "\\ge", after: "" },
  { label: "≠", title: "Не равно", before: "\\ne", after: "" },
  { label: "≈", title: "Приближенно равно", before: "\\approx", after: "" },

  { label: "∀", title: "Для любого", before: "\\forall", after: "" },
  { label: "∃", title: "Существует", before: "\\exists", after: "" },
  { label: "⇒", title: "Следовательно", before: "\\Rightarrow", after: "" },
  { label: "⇔", title: "Равносильно", before: "\\Leftrightarrow", after: "" },

  { label: "∈", title: "Принадлежит", before: "\\in", after: "" },
  { label: "∉", title: "Не принадлежит", before: "\\notin", after: "" },
  { label: "⊂", title: "Строгое подмножество", before: "\\subset", after: "" },
  { label: "⊆", title: "Подмножество", before: "\\subseteq", after: "" },
  { label: "∪", title: "Объединение", before: "\\cup", after: "" },
  { label: "∩", title: "Пересечение", before: "\\cap", after: "" },

  { label: "ε", title: "Эпсилон", before: "\\varepsilon", after: "" },
  { label: "δ", title: "Дельта", before: "\\delta", after: "" },
  { label: "σ", title: "Сигма", before: "\\sigma", after: "" },
  { label: "ξ", title: "Кси", before: "\\xi", after: "" },
  { label: "α", title: "Альфа", before: "\\alpha", after: "" },
  { label: "β", title: "Бета", before: "\\beta", after: "" },
  { label: "γ", title: "Гамма", before: "\\gamma", after: "" },
  { label: "φ", title: "Фи", before: "\\varphi", after: "" },
  { label: "∂", title: "Частная производная", before: "\\partial", after: "" },

  { label: "ℝ", title: "Множество действительных чисел", before: "\\mathbb{R}", after: "" },
  { label: "ℕ", title: "Множество натуральных чисел", before: "\\mathbb{N}", after: "" },
  { label: "ℤ", title: "Множество целых чисел", before: "\\mathbb{Z}", after: "" },
  { label: "ℚ", title: "Множество рациональных чисел", before: "\\mathbb{Q}", after: "" }
];

const COLLAPSED_SNIPPET_COUNT = 12;

export default function LatexToolbar({
  value,
  onChange,
  textareaRef,
  onInsert
}: {
  value: string;
  onChange: (value: string) => void;
  textareaRef: RefObject<HTMLTextAreaElement | null>;
  onInsert?: () => void;
}) {
  const [toolbarExpanded, setToolbarExpanded] = useState(false);
  const visibleSnippets = toolbarExpanded ? snippets : snippets.slice(0, COLLAPSED_SNIPPET_COUNT);

  function insertSnippet(before: string, after: string, cursorFromEnd = after.length) {
    const textarea = textareaRef.current;
    const start = textarea?.selectionStart ?? value.length;
    const end = textarea?.selectionEnd ?? value.length;
    const selected = value.slice(start, end);
    const next = `${value.slice(0, start)}${before}${selected}${after}${value.slice(end)}`;
    const cursor = start + before.length + selected.length + after.length - cursorFromEnd;

    onChange(next);
    onInsert?.();
    window.requestAnimationFrame(() => {
      textareaRef.current?.focus();
      textareaRef.current?.setSelectionRange(cursor, cursor);
    });
  }

  return (
    <div className={toolbarExpanded ? "latex-toolbar expanded" : "latex-toolbar collapsed"} aria-label="Быстрые вставки LaTeX">
      {visibleSnippets.map((snippet) => (
        <button
          key={snippet.title}
          type="button"
          className="latex-tool-button"
          title={snippet.title}
          onMouseDown={(event) => event.preventDefault()}
          onClick={() => insertSnippet(snippet.before, snippet.after, snippet.cursorFromEnd)}
        >
          {snippet.label}
        </button>
      ))}
      <button
        type="button"
        className="latex-tool-button latex-toolbar-toggle"
        aria-expanded={toolbarExpanded}
        onClick={() => setToolbarExpanded((expanded) => !expanded)}
      >
        {toolbarExpanded ? "Свернуть" : `Еще ${snippets.length - COLLAPSED_SNIPPET_COUNT}`}
      </button>
    </div>
  );
}
