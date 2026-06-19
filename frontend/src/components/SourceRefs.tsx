import type { SourceRef } from "../api/client";

export default function SourceRefs({ refs }: { refs?: SourceRef[] }) {
  if (!refs?.length) return null;
  return (
    <div className="sources">
      <h4>Источники</h4>
      <ul>
        {refs.map((ref, index) => (
          <li key={`${ref.file}-${ref.page}-${index}`}>
            <b>{ref.file}</b>
            {ref.page ? `, стр. ${ref.page}` : ""}
            {ref.quote ? <p>{ref.quote}</p> : null}
          </li>
        ))}
      </ul>
    </div>
  );
}

