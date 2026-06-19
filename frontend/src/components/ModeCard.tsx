export default function ModeCard({ title, text, href }: { title: string; text: string; href: string }) {
  return (
    <a className="mode-card" href={href}>
      <strong>{title}</strong>
      <span>{text}</span>
    </a>
  );
}

