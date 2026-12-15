import { useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import { api, Edition, Operations, Run, names, date, events } from "../api";

export function Office({
  ctx: context,
  run,
  reload,
}: {
  ctx: Edition;
  run: Run;
  reload: () => Promise<Edition>;
}) {
  const path = "/core/editions/" + context.editionId;
  const [ops, set] = useState<Operations>();
  const isAdmin = context.roles.includes("organizer");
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
          {ops?.talks.map((talk) => (
            <section key={talk.id} className="panel stack">
              <span className={"tag " + talk.status}>{names[talk.status]}</span>
              <h3>
                {talk.public?.title ||
                  context.authors[talk.speaker] ||
                  talk.speaker}
              </h3>
              <small>ID {talk.id}</small>
              <p>
                {talk.history
                  .map((event) => events[event.type] || event.type)
                  .join(" → ")}
              </p>
              {talk.status === "accepted" && (
                <p>Можно начать подготовку. Ожидается ответ спикера.</p>
              )}
              {talk.status === "declined" && <p>Место доступно для замены.</p>}
              {talk.slot && (
                <strong>{date(talk.slot, context.timezone)}</strong>
              )}
              {isAdmin && talk.status === "confirmed" && (
                <form
                  onSubmit={(event) => {
                    event.preventDefault();
                    const when = String(
                      new FormData(event.currentTarget).get("slot"),
                    );
                    act("slots/" + talk.id, {
                      slot:
                        when +
                        ":00" +
                        (context.timezone === "Asia/Omsk"
                          ? "+06:00"
                          : "+05:00"),
                    });
                  }}
                >
                  <label>
                    Начало · {context.timezone}
                    <input name="slot" type="datetime-local" required />
                  </label>
                  <div className="row">
                    <button>Назначить время</button>
                    {talk.slot && (
                      <button
                        type="button"
                        onClick={() => act("slots/" + talk.id, { slot: null })}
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
              <p>До {date(context.deadline, context.timezone)}</p>
              <form
                onSubmit={(event) => {
                  event.preventDefault();
                  const form = new FormData(event.currentTarget);
                  act("deadline", {
                    deadline:
                      String(form.get("deadline")) +
                      ":00" +
                      (context.timezone === "Asia/Omsk" ? "+06:00" : "+05:00"),
                    reason: form.get("reason"),
                  });
                }}
              >
                <label>
                  Новый срок · {context.timezone}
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
            {ops?.letters.map((letter) => (
              <article key={letter.id}>
                <strong>{letter.subject}</strong>
                <p>
                  {letter.recipient} ·{" "}
                  {letter.sent ? "Отправлено" : letter.error || "В очереди"} ·
                  Попыток {letter.attempts}
                </p>
                {letter.error && isAdmin && (
                  <button
                    onClick={() => act("letters/" + letter.id + "/retry")}
                  >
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
