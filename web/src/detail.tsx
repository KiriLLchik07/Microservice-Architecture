import { useState } from "react";
import { Paperclip, Send, Save, ArrowLeft, RefreshCw } from "lucide-react";
import {
  api,
  Content,
  fields,
  events,
  Edition,
  Run,
  root,
  Detail,
  date,
  names,
  Problem,
} from "./api";

type Props = {
  data: Detail;
  ctx: Edition;
  run: Run;
  refresh: (id: string) => Promise<void>;
  back: () => void;
};
const defaults: Content = {
  title: "",
  abstract: "",
  benefit: "",
  audience: "",
  format: "Доклад",
  duration: 30,
  language: "Русский",
  committeeNotes: "",
  coauthors: [],
  publicDescription: "",
};
export function Editor({
  data,
  ctx,
  run,
  refresh,
  back,
}: Omit<Props, "data"> & { data?: Detail }) {
  const [form, set] = useState({ ...defaults, ...data?.content });
  const [errors, mark] = useState<Record<string, string>>({});
  const [saved, remember] = useState(data);
  const revise = saved?.status === "submitted";
  const closed = new Date(ctx.deadline) <= new Date();
  function field(k: keyof Content, multi = false, options?: string[]) {
    const attr = {
      value: String(form[k] ?? ""),
      "aria-invalid": !!errors[k],
      onChange: (
        e: React.ChangeEvent<
          HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement
        >,
      ) => {
        set({
          ...form,
          [k]:
            k === "duration"
              ? e.target.value
                ? Number(e.target.value)
                : null
              : e.target.value,
        });
        mark({ ...errors, [k]: "" });
      },
    };
    return (
      <label>
        {fields[k]}
        {options ? (
          <select {...attr}>
            {options.map((v) => (
              <option key={v}>{v}</option>
            ))}
          </select>
        ) : multi ? (
          <textarea {...attr} rows={k === "abstract" ? 5 : 3} />
        ) : (
          <input
            {...attr}
            type={k === "duration" ? "number" : "text"}
            min={5}
            max={180}
            maxLength={k === "title" ? 180 : undefined}
          />
        )}
        {errors[k] && <em>{errors[k]}</em>}
      </label>
    );
  }
  async function save(submit: boolean) {
    try {
      const { hasFile, ...body } = form;
      if (hasFile && body.attachment === undefined && saved) {
        const r = await fetch(
          root +
            "/" +
            saved.id +
            "/revisions/" +
            (saved.current || "draft") +
            "/file",
          {
            headers: {
              Authorization: "Bearer " + sessionStorage.getItem("session"),
            },
          },
        );
        if (!r.ok)
          throw new Problem(
            "Не удалось получить вложение. Попробуйте ещё раз.",
          );
        body.attachment = await r.text();
      }
      if (revise) {
        await api(
          root + "/" + saved.id + "/revisions",
          { baseVersion: saved.version, content: body },
          saved.version,
        );
        await refresh(saved.id);
        return;
      }
      const result = saved
        ? await api<Detail>(
            root + "/" + saved.id + "/draft",
            body,
            saved.version,
            "PATCH",
          )
        : await api<Detail>(root, { editionId: ctx.editionId, content: body });
      remember(result);
      if (submit)
        await api(root + "/" + result.id + "/submit", {}, result.version);
      await refresh(result.id);
    } catch (e) {
      if (e instanceof Problem) mark(e.errors);
      throw e;
    }
  }
  return (
    <>
      <button className="link" onClick={back}>
        <ArrowLeft size={17} />
        Назад
      </button>
      <h1>{revise ? "Новая версия" : saved ? "Черновик" : "Новая заявка"}</h1>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          run(
            () => save(true),
            revise ? "Версия сохранена" : "Заявка отправлена",
          );
        }}
      >
        <div className="columns">
          <section className="panel stack">
            <h2>О докладе</h2>
            {field("title")}
            {field("abstract", true)}
            {field("audience")}
            {field("benefit", true)}
            <div className="row">
              {field("format", false, ["Доклад", "Мастер-класс", "Дискуссия"])}
              {field("duration")}
              {field("language")}
            </div>
            <label>
              Соавторы
              <select
                value=""
                onChange={(e) => {
                  if (e.target.value)
                    set({
                      ...form,
                      coauthors: [...form.coauthors, e.target.value],
                    });
                }}
              >
                <option value="">Добавить соавтора</option>
                {Object.entries(ctx.authors)
                  .filter(
                    ([u]) => u !== ctx.user && !form.coauthors.includes(u),
                  )
                  .map(([u, n]) => (
                    <option key={u} value={u}>
                      {n}
                    </option>
                  ))}
              </select>
            </label>
            <div className="row">
              {form.coauthors.map((u) => (
                <button
                  type="button"
                  key={u}
                  onClick={() =>
                    set({
                      ...form,
                      coauthors: form.coauthors.filter((x) => x !== u),
                    })
                  }
                >
                  {ctx.authors[u]} ×
                </button>
              ))}
            </div>
          </section>
          <aside className="stack">
            <section className="panel stack">
              <h2>Публикация</h2>
              {field("publicDescription", true)}
              <p>В программу попадут название, авторы и это описание.</p>
            </section>
            <section className="panel stack">
              <h2>Только для комитета</h2>
              {field("committeeNotes", true)}
              <label>
                Текстовый файл · UTF-8 до 64 КБ
                <input
                  type="file"
                  accept=".txt,text/plain"
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    if (f)
                      run(async () => {
                        if (f.size > 65536)
                          throw new Problem("Выберите файл меньше 64 КБ");
                        let attachment;
                        try {
                          attachment = new TextDecoder("utf-8", {
                            fatal: true,
                          }).decode(await f.arrayBuffer());
                        } catch {
                          throw new Problem("Сохраните текстовый файл в UTF-8");
                        }
                        set((old) => ({ ...old, attachment }));
                      });
                  }}
                />
              </label>
              {(form.attachment || form.hasFile) && (
                <button
                  type="button"
                  onClick={() =>
                    set({ ...form, attachment: "", hasFile: false })
                  }
                >
                  Убрать вложение
                </button>
              )}
            </section>
          </aside>
        </div>
        <div className="actions">
          {!revise && (
            <button
              type="button"
              onClick={() => run(() => save(false), "Черновик сохранён")}
            >
              <Save size={17} />
              Сохранить черновик
            </button>
          )}
          <button className="primary" disabled={!revise && closed}>
            <Send size={17} />
            {revise
              ? closed
                ? "Предложить правку ПК"
                : "Сохранить версию"
              : "Подать заявку"}
          </button>
        </div>
      </form>
    </>
  );
}

export function Application(props: Props) {
  const { data: a, ctx: c, run, refresh, back } = props;
  const [editing, edit] = useState(false),
    [rid, view] = useState(a.current),
    [msg, text] = useState(""),
    [aud, channel] = useState("speaker");
  const [person, pick] = useState(""),
    [reason, explain] = useState(""),
    [feedback, report] = useState(""),
    [why, justify] = useState("");
  const [scores, score] = useState<Record<string, number>>({});
  const owner = a.view === "owner",
    committee = a.view === "committee",
    active = a.status === "submitted",
    closed = Date.now() >= Date.parse(c.deadline);
  const selected = a.revisions.find((r) => r.id === rid),
    content = selected?.content || a.content;
  const who = (id: string) => c.authors[id] || c.reviewers[id] || id;
  const cmd = (
    action: string,
    data: object = {},
    done = "Сохранено",
    after?: () => void,
  ) =>
    run(async () => {
      await api(root + "/" + a.id + "/" + action, data, a.version);
      after?.();
      if (action === "recusals" && !committee) {
        back();
        return;
      }
      await refresh(a.id);
    }, done);
  if (editing) return <Editor {...props} back={() => edit(false)} />;
  const assignment = a.assignments?.find((m) => m.user === c.user && m.active);
  const reviewAllowed =
    assignment &&
    !a.reviews?.some((r) => r.user === c.user && r.revisionId === a.current);
  return (
    <>
      <div className="row">
        <button className="link" onClick={back}>
          <ArrowLeft size={17} />
          Все заявки
        </button>
        <button className="link" onClick={() => run(() => refresh(a.id))}>
          <RefreshCw size={16} />
          Обновить
        </button>
      </div>
      <div className="heading">
        <h1>{a.title}</h1>
        <span className={"tag " + a.status}>{names[a.status]}</span>
      </div>
      <p className="meta">
        ID {a.id} · {who(a.owner)}
      </p>
      {a.decision && (
        <section className="notice">
          <b>Решение комитета · {names[a.decision.result]}</b>
          <p>{a.decision.feedback}</p>
        </section>
      )}
      <div className="columns">
        <div className="stack">
          <section className="panel stack">
            <h2>Заявка</h2>
            {!!a.revisions.length && (
              <label>
                Версия
                <select value={rid} onChange={(e) => view(e.target.value)}>
                  {a.revisions.map((r, i) => (
                    <option value={r.id} key={r.id}>
                      №{i + 1} ·{" "}
                      {r.id === a.current
                        ? "Действующая"
                        : r.status === "pending"
                          ? "На согласовании"
                          : r.status === "rejected"
                            ? "Отклонена"
                            : "Архив"}
                    </option>
                  ))}
                </select>
                {selected && <small>{date(selected.at, c.timezone)}</small>}
              </label>
            )}
            {(
              [
                "title",
                "abstract",
                "audience",
                "benefit",
                "format",
                "duration",
                "language",
                "publicDescription",
                "committeeNotes",
              ] as const
            ).map((k) => (
              <div key={k}>
                <strong>{fields[k]}</strong>
                <p>{content[k] || "—"}</p>
              </div>
            ))}
            {!!content.coauthors.length && (
              <p>Соавторы · {content.coauthors.map(who).join(", ")}</p>
            )}
            {content.hasFile && (
              <button
                onClick={() =>
                  run(() =>
                    api(
                      root +
                        "/" +
                        a.id +
                        "/revisions/" +
                        (rid || "draft") +
                        "/file",
                    ),
                  )
                }
              >
                <Paperclip size={16} />
                Скачать вложение ПК
              </button>
            )}
          </section>
          {(active || a.messages.length > 0) && (
            <section className="panel stack">
              <h2>Обсуждение</h2>
              {a.messages.map((m, i) => (
                <article
                  className={m.audience === "internal" ? "internal" : "message"}
                  key={i}
                >
                  <strong>
                    {m.fromSpeaker ? "Спикер" : m.by ? who(m.by) : "Комитет"} ·{" "}
                    {m.audience === "internal" ? "Только ПК · " : ""}Версия{" "}
                    {a.revisions.findIndex((r) => r.id === m.revisionId) + 1}
                  </strong>
                  <p>{m.text}</p>
                  <small>{date(m.at, c.timezone)}</small>
                </article>
              ))}
              {active && rid === a.current && (
                <>
                  {!owner && (
                    <label>
                      Получатели
                      <select
                        value={aud}
                        onChange={(e) => channel(e.target.value)}
                      >
                        <option value="speaker">Спикер и ПК</option>
                        <option value="internal">Только ПК</option>
                      </select>
                    </label>
                  )}
                  <textarea
                    aria-label="Сообщение"
                    value={msg}
                    onChange={(e) => text(e.target.value)}
                    placeholder={
                      owner
                        ? "Ответить комитету"
                        : aud === "internal"
                          ? "Внутренний комментарий"
                          : "Вопрос спикеру"
                    }
                  />
                  <button
                    disabled={!msg.trim()}
                    onClick={() =>
                      cmd(
                        "messages",
                        { text: msg, audience: aud, revisionId: a.current },
                        "Отправлено",
                        () => text(""),
                      )
                    }
                  >
                    Отправить сообщение
                  </button>
                </>
              )}
            </section>
          )}
        </div>
        <aside className="stack">
          {owner && (
            <section className="panel stack">
              <h2>Мои действия</h2>
              {a.pending && <p>Новая версия ожидает согласования ПК.</p>}
              {((active && !a.pending) || a.status === "draft") && (
                <button onClick={() => edit(true)}>
                  {active ? "Изменить заявку" : "Редактировать черновик"}
                </button>
              )}
              {a.status === "draft" && !closed && (
                <button className="primary" onClick={() => cmd("submit")}>
                  Подать заявку
                </button>
              )}
              {active && !closed && (
                <button
                  className="danger"
                  onClick={() => confirm("Отозвать заявку?") && cmd("withdraw")}
                >
                  Отозвать заявку
                </button>
              )}
              {a.status === "accepted" && (
                <button
                  className="primary"
                  onClick={() => cmd("participation", { result: "confirmed" })}
                >
                  Подтвердить участие
                </button>
              )}
              {["accepted", "confirmed"].includes(a.status) && (
                <button
                  className="danger"
                  onClick={() =>
                    confirm("Отказаться от выступления?") &&
                    cmd("participation", { result: "declined" })
                  }
                >
                  Отказаться от участия
                </button>
              )}
              <p>Приём до {date(c.deadline, c.timezone)}</p>
            </section>
          )}
          {committee && active && a.pending && (
            <section className="panel stack">
              <h2>Правка после срока</h2>
              {rid !== a.pending ? (
                <button onClick={() => view(a.pending!)}>
                  Открыть предложение
                </button>
              ) : (
                <>
                  <button onClick={() => cmd("approve")} className="primary">
                    Согласовать
                  </button>
                  <button onClick={() => cmd("reject")}>
                    Отклонить правку
                  </button>
                </>
              )}
            </section>
          )}
          {committee && (
            <section className="panel stack">
              <h2>Рецензенты</h2>
              {a.assignments?.map((m, i) => (
                <p key={i}>
                  {who(m.user)} ·{" "}
                  {m.active ? "Назначен" : m.reason || "Закрыто"}
                </p>
              ))}
              {active && (
                <>
                  <select
                    aria-label="Рецензент"
                    value={person}
                    onChange={(e) => pick(e.target.value)}
                  >
                    <option value="">Выберите рецензента</option>
                    {Object.entries(c.reviewers).map(([id, name]) => (
                      <option
                        key={id}
                        value={id}
                        disabled={a.conflicts?.includes(id)}
                      >
                        {name}
                      </option>
                    ))}
                  </select>
                  <button
                    className="primary"
                    disabled={!person}
                    onClick={() => cmd("assignments", { reviewerId: person })}
                  >
                    Назначить
                  </button>
                </>
              )}
            </section>
          )}
          {active && (committee || assignment) && (
            <section className="panel stack">
              <h3>Конфликт интересов</h3>
              <input
                aria-label="Причина отвода"
                placeholder="Причина отвода"
                value={reason}
                onChange={(e) => explain(e.target.value)}
              />
              <button
                className="danger"
                disabled={!reason.trim() || (committee && !person)}
                onClick={() =>
                  cmd(
                    "recusals",
                    { reviewerId: committee ? person : c.user, reason },
                    "Отвод сохранён",
                  )
                }
              >
                {committee ? "Отвести рецензента" : "Заявить самоотвод"}
              </button>
            </section>
          )}
          {active && reviewAllowed && rid === a.current && (
            <section className="panel stack">
              <h2>Ваша рецензия</h2>
              {c.criteria.map((k) => (
                <label key={k}>
                  {k}
                  <select
                    aria-label={k}
                    value={scores[k] || ""}
                    onChange={(e) =>
                      score({ ...scores, [k]: Number(e.target.value) })
                    }
                  >
                    <option value="">Выберите оценку</option>
                    {[1, 2, 3, 4, 5].map((x) => (
                      <option key={x}>{x}</option>
                    ))}
                  </select>
                </label>
              ))}
              <textarea
                value={why}
                onChange={(e) => justify(e.target.value)}
                placeholder="Обоснование"
              />
              <button
                className="primary"
                disabled={!why.trim() || !c.criteria.every((k) => scores[k])}
                onClick={() =>
                  cmd("reviews", { revisionId: rid, scores, rationale: why })
                }
              >
                Сохранить рецензию
              </button>
            </section>
          )}
          {a.reviews?.map((r, i) => (
            <section className="panel stack" key={i}>
              <h3>
                {who(r.user)} · версия{" "}
                {a.revisions.findIndex((v) => v.id === r.revisionId) + 1}
              </h3>
              {a.conflicts?.includes(r.user) && (
                <em>Отвод · оценка не учитывается</em>
              )}
              {Object.entries(r.scores).map(([k, v]) => (
                <p key={k}>
                  {k} · {v}/5
                </p>
              ))}
              <p>{r.rationale}</p>
            </section>
          ))}
          {committee && active && rid === a.current && !a.pending && (
            <section className="panel stack">
              <h2>Решение ПК</h2>
              <textarea
                value={feedback}
                onChange={(e) => report(e.target.value)}
                placeholder="Обратная связь спикеру"
              />
              <div className="row">
                {["accepted", "rejected"].map((result) => (
                  <button
                    key={result}
                    className={result === "accepted" ? "primary" : "danger"}
                    disabled={!feedback.trim()}
                    onClick={() =>
                      cmd("decisions", { result, feedback, revisionId: rid })
                    }
                  >
                    {result === "accepted" ? "Принять" : "Отклонить"}
                  </button>
                ))}
              </div>
            </section>
          )}
          {!!a.outbox?.length && (
            <section className="panel stack">
              <h3>Доставка в ядро</h3>
              {a.outbox.map((e, i) => (
                <p key={i}>
                  {events[e.type] || e.type} ·{" "}
                  {e.sent
                    ? "Доставлено"
                    : e.error
                      ? "Повтор после сбоя"
                      : "В очереди"}
                </p>
              ))}
            </section>
          )}
        </aside>
      </div>
    </>
  );
}
