import katex from "katex";

type Token =
  | { kind: "text"; value: string }
  | { kind: "math"; value: string; displayMode: boolean; original: string };

const mathPattern = /(\$\$[\s\S]+?\$\$|\\\\\[[\s\S]+?\\\\\]|\\\\\([\s\S]+?\\\\\)|\\\[[\s\S]+?\\\]|\\\([\s\S]+?\\\)|\$[^$\n]+?\$|\[[^\]\n]+?\]|\([^()\n]+?\))/g;

function isPlainBracketMath(original: string) {
  return (original.startsWith("[") && original.endsWith("]")) || (original.startsWith("(") && original.endsWith(")"));
}

function isLikelyMath(value: string) {
  const trimmed = value.trim();
  if (trimmed.length < 2) return false;
  if (/\\[A-Za-z]+/.test(trimmed)) return true;
  if (/[_^=<>+\-*/]|\\{|\\}|[{}]|[∑∫√∞≤≥≠≈→]/.test(trimmed)) return true;
  if (/\b(?:lim|sin|cos|tg|ctg|ln|log|exp|sqrt|sum|int|max|min)\b/i.test(trimmed)) return true;
  if (/[A-Za-zА-Яа-яЁё]\s*\d|\d\s*[A-Za-zА-Яа-яЁё]/.test(trimmed)) return true;
  return false;
}

function tokenize(text: string): Token[] {
  const tokens: Token[] = [];
  let lastIndex = 0;

  for (const match of text.matchAll(mathPattern)) {
    const original = match[0];
    const index = match.index ?? 0;
    const plainBracketMath = isPlainBracketMath(original);
    const plainValue = plainBracketMath ? original.slice(1, -1).trim() : "";
    if (plainBracketMath && !isLikelyMath(plainValue)) {
      continue;
    }

    if (index > lastIndex) {
      tokens.push({ kind: "text", value: text.slice(lastIndex, index) });
    }

    const displayMode = original.startsWith("$$") || original.startsWith("\\[") || original.startsWith("\\\\[") || original.startsWith("[");
    const value = original.startsWith("$$")
      ? original.slice(2, -2)
      : original.startsWith("\\\\[")
        ? original.slice(3, -3)
        : original.startsWith("\\\\(")
          ? original.slice(3, -3)
      : original.startsWith("\\[")
        ? original.slice(2, -2)
        : original.startsWith("\\(")
          ? original.slice(2, -2)
          : plainBracketMath
            ? original.slice(1, -1)
          : original.slice(1, -1);

    tokens.push({ kind: "math", value: value.trim(), displayMode, original });
    lastIndex = index + original.length;
  }

  if (lastIndex < text.length) {
    tokens.push({ kind: "text", value: text.slice(lastIndex) });
  }

  return tokens;
}

function renderText(value: string, keyPrefix: string) {
  return value.split("\n").map((line, index, lines) => (
    <span key={`${keyPrefix}-${index}`}>
      {line}
      {index < lines.length - 1 ? <br /> : null}
    </span>
  ));
}

function renderMath(token: Extract<Token, { kind: "math" }>, key: string) {
  try {
    return (
      <span
        key={key}
        className={token.displayMode ? "math-block" : "math-inline"}
        dangerouslySetInnerHTML={{
          __html: katex.renderToString(token.value, {
            displayMode: token.displayMode,
            throwOnError: false,
            strict: false
          })
        }}
      />
    );
  } catch {
    return <code key={key}>{token.original}</code>;
  }
}

function renderParagraph(paragraph: string, paragraphIndex: number) {
  return tokenize(paragraph).map((token, tokenIndex) => {
    const key = `${paragraphIndex}-${tokenIndex}`;
    if (token.kind === "text") {
      return renderText(token.value, key);
    }
    return renderMath(token, key);
  });
}

function normalizeVisibleEscapes(text: string) {
  const normalized = text
    .replace(/\\r\\n(?![A-Za-z])/g, "\n")
    .replace(/\\n(?![A-Za-z])/g, "\n")
    .replace(/\\r(?![A-Za-z])/g, "\n");

  const trimmed = normalized.trim();
  const maybeWrappedMath =
    trimmed.length > 0 &&
    !trimmed.includes(" ") &&
    !trimmed.startsWith("$") &&
    !trimmed.startsWith("\\(") &&
    !trimmed.startsWith("\\\\(") &&
    /\\\\?[A-Za-z]+|[_^{}]/.test(trimmed);

  return maybeWrappedMath ? `\\(${normalized}\\)` : normalized;
}

export default function FormulaRenderer({ text }: { text: string }) {
  const normalized = normalizeVisibleEscapes(text);
  const paragraphs = normalized.split(/\n{2,}/).filter((paragraph) => paragraph.trim().length > 0);

  if (!paragraphs.length) {
    return null;
  }

  return (
    <div className="formula-text">
      {paragraphs.map((paragraph, index) => (
        <p key={index}>{renderParagraph(paragraph, index)}</p>
      ))}
    </div>
  );
}
