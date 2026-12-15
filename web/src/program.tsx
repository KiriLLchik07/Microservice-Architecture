import { useEffect, useState } from "react";
import { CalendarDays } from "lucide-react";
import { api, Run, Talk, date } from "./api";

export function Public({ id, run }: { id: string; run: Run }) {
  const [program, set] = useState<{
    name: string;
    timezone: string;
    talks: Talk[];
  }>();
  useEffect(() => {
    run(async () => set(await api("/core/program/" + id)));
  }, [id]);
  return (
    <>
      <h1>Программа</h1>
      <p>{program?.name}</p>
      {program?.talks.map((t) => (
        <section className="panel stack" key={t.id}>
          <small>{date(t.slot, program.timezone)}</small>
          <h2>{t.title}</h2>
          <strong>{t.authors.join(", ")}</strong>
          <p>{t.description}</p>
        </section>
      ))}
      {program && !program.talks.length && (
        <div className="empty">
          <CalendarDays />
          <h3>Программа пока не опубликована</h3>
        </div>
      )}
    </>
  );
}
