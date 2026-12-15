import { useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import { api, Edition, Operations, Run, names, date, events } from "./api";

export function Office({
  ctx: c,
  run,
  reload,
}: {
  ctx: Edition;
  run: Run;
  reload: () => Promise<Edition>;
}) {
  const path = "/core/editions/" + c.editionId;
  const [ops, set] = useState<Operations>();
  const isAdmin = c.roles.includes("organizer");
  async function load() {
    set(await api(path + "/operations"));
  }
  useEffect(() => {
    run(load);
  }, [path]);
  const act = (action: string, data: object = {}) =>
    run(async () => {
      await api(path + "/" + action, data);
      await load();
      await reload();
    }, "Сохранено");
  return (
    <>
      <div className="heading">
        <h1>{isAdmin ? "Рабочий план" : "Подготовка докладов"}</h1>
        <button onClick={() => run(load)}>
          <RefreshCw size={17} />
          Обновить
        </button>
      </div>
      <div className="columns">
        <div className="stack">
          {isAdmin && (
            <section className="panel stack">
              <h2>Публикация</h2>
              <p>
                Публикуются только подтверждённые выступления с назначенным
                временем. Публичный список сменится целиком.
              </p>
              <button
                className="primary"
                onClick={() =>
                  confirm("Опубликовать текущий план?") && act("publish")
                }
              >
                Опубликовать программу
              </button>
            </section>
          )}
          {ops?.talks.length === 0 && (
            <div className="empty">Сюда попадут результаты отбора.</div>
          )}
          {ops?.talks.map((t) => (
            <section key={t.id} className="panel stack">
              <span className={"tag " + t.status}>{names[t.status]}</span>
              <h3>{t.public?.title || c.authors[t.speaker] || t.speaker}</h3>
              <small>ID {t.id}</small>
              <p>
                {t.history.map((x) => events[x.type] || x.type).join(" → ")}
              </p>
              {t.status === "accepted" && (
                <p>Можно начать подготовку. Ожидается ответ спикера.</p>
              )}
              {t.status === "declined" && <p>Место доступно для замены.</p>}
              {t.slot && <strong>{date(t.slot, c.timezone)}</strong>}
              {isAdmin && t.status === "confirmed" && (
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    const when = String(
                      new FormData(e.currentTarget).get("slot"),
                    );
                    act("slots/" + t.id, {
                      slot:
                        when +
                        ":00" +
                        (c.timezone === "Asia/Omsk" ? "+06:00" : "+05:00"),
                    });
                  }}
                >
                  <label>
                    Начало · {c.timezone}
                    <input name="slot" type="datetime-local" required />
                  </label>
                  <div className="row">
                    <button>Назначить время</button>
                    {t.slot && (
                      <button
                        type="button"
                        onClick={() => act("slots/" + t.id, { slot: null })}
                      >
                        Освободить
                      </button>
                    )}
                  </div>
                </form>
              )}
            </section>
          ))}
        </div>
        <aside className="stack">
          {isAdmin && (
            <section className="panel stack">
              <h2>Приём заявок</h2>
              <p>До {date(c.deadline, c.timezone)}</p>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  const form = new FormData(e.currentTarget);
                  act("deadline", {
                    deadline:
                      String(form.get("deadline")) +
                      ":00" +
                      (c.timezone === "Asia/Omsk" ? "+06:00" : "+05:00"),
                    reason: form.get("reason"),
                  });
                }}
              >
                <label>
                  Новый срок · {c.timezone}
                  <input required type="datetime-local" name="deadline" />
                </label>
                <input required name="reason" placeholder="Причина изменения" />
                <button>Изменить срок</button>
              </form>
            </section>
          )}
          <section className="panel stack">
            <h2>Служебные письма</h2>
            {!ops?.letters.length && <p>Писем пока нет.</p>}
            {ops?.letters.map((l) => (
              <article key={l.id}>
                <strong>{l.subject}</strong>
                <p>
                  {l.recipient} ·{" "}
                  {l.sent ? "Отправлено" : l.error || "В очереди"} · Попыток{" "}
                  {l.attempts}
                </p>
                {l.error && isAdmin && (
                  <button onClick={() => act("letters/" + l.id + "/retry")}>
                    Повторить отправку
                  </button>
                )}
              </article>
            ))}
          </section>
        </aside>
      </div>
    </>
  );
}
