import { useState } from "react";
import { Paperclip, ArrowLeft, RefreshCw } from "lucide-react";
import { api, fields, events, root, date, names } from "../api";
import { Editor, ApplicationProps } from "./Editor";
export function Application(props: ApplicationProps) {
  const { data: application, ctx: context, run, refresh, back } = props;
  const [editing, edit] = useState(false),
    [rid, view] = useState(application.current),
    [msg, text] = useState(""),
    [aud, channel] = useState("speaker");
  const [person, pick] = useState(""),
    [reason, explain] = useState(""),
    [feedback, report] = useState(""),
    [why, justify] = useState("");
  const [scores, setScores] = useState<Record<string, number>>({});
  const owner = application.view === "owner",
    committee = application.view === "committee",
    active = application.status === "submitted",
    closed = Date.now() >= Date.parse(context.deadline);
  const selected = application.revisions.find(
      (revision) => revision.id === rid,
    ),
    content = selected?.content || application.content;
  const who = (id: string) =>
    context.authors[id] || context.reviewers[id] || id;
  const cmd = (
    action: string,
    data: object = {},
    done = "Сохранено",
    after?: () => void,
  ) =>
    run(async () => {
      await api(
        root + "/" + application.id + "/" + action,
        data,
        application.version,
      );
      after?.();
      if (action === "recusals" && !committee) {
        back();
        return;
      }
      await refresh(application.id);
    }, done);
  if (editing) return <Editor {...props} back={() => edit(false)} />;
  const assignment = application.assignments?.find(
    (candidate) => candidate.user === context.user && candidate.active,
  );
  const reviewAllowed =
    assignment &&
    !application.reviews?.some(
      (review) =>
        review.user === context.user &&
        review.revisionId === application.current,
    );
  return (
    <>
      <div className="row">
        <button className="link" onClick={back}>
          <ArrowLeft size={17} />
          Все заявки
        </button>
        <button
          className="link"
          onClick={() => run(() => refresh(application.id))}
        >
          <RefreshCw size={16} />
          Обновить
        </button>
      </div>
      <div className="heading">
        <h1>{application.title}</h1>
        <span className={"tag " + application.status}>
          {names[application.status]}
        </span>
      </div>
      <p className="meta">
        ID {application.id} · {who(application.owner)}
      </p>
      {application.decision && (
        <section className="notice">
          <b>Решение комитета · {names[application.decision.result]}</b>
          <p>{application.decision.feedback}</p>
        </section>
      )}
      <div className="columns">
        <div className="stack">
          <section className="panel stack">
            <h2>Заявка</h2>
            {!!application.revisions.length && (
              <label>
                Версия
                <select
                  value={rid}
                  onChange={(event) => view(event.target.value)}
                >
                  {application.revisions.map((revision, index) => (
                    <option value={revision.id} key={revision.id}>
                      №{index + 1} ·{" "}
                      {revision.id === application.current
                        ? "Действующая"
                        : revision.status === "pending"
                          ? "На согласовании"
                          : revision.status === "rejected"
                            ? "Отклонена"
                            : "Архив"}
                    </option>
                  ))}
                </select>
                {selected && (
                  <small>{date(selected.at, context.timezone)}</small>
                )}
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
            ).map((fieldName) => (
              <div key={fieldName}>
                <strong>{fields[fieldName]}</strong>
                <p>{content[fieldName] || "—"}</p>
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
                        application.id +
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
          {(active || application.messages.length > 0) && (
            <section className="panel stack">
              <h2>Обсуждение</h2>
              {application.messages.map((message, index) => (
                <article
                  className={
                    message.audience === "internal" ? "internal" : "message"
                  }
                  key={index}
                >
                  <strong>
                    {message.fromSpeaker
                      ? "Спикер"
                      : message.by
                        ? who(message.by)
                        : "Комитет"}{" "}
                    · {message.audience === "internal" ? "Только ПК · " : ""}
                    Версия{" "}
                    {application.revisions.findIndex(
                      (revision) => revision.id === message.revisionId,
                    ) + 1}
                  </strong>
                  <p>{message.text}</p>
                  <small>{date(message.at, context.timezone)}</small>
                </article>
              ))}
              {active && rid === application.current && (
                <>
                  {!owner && (
                    <label>
                      Получатели
                      <select
                        value={aud}
                        onChange={(event) => channel(event.target.value)}
                      >
                        <option value="speaker">Спикер и ПК</option>
                        <option value="internal">Только ПК</option>
                      </select>
                    </label>
                  )}
                  <textarea
                    aria-label="Сообщение"
                    value={msg}
                    onChange={(event) => text(event.target.value)}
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
                        {
                          text: msg,
                          audience: aud,
                          revisionId: application.current,
                        },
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
              {application.pending && (
                <p>Новая версия ожидает согласования ПК.</p>
              )}
              {((active && !application.pending) ||
                application.status === "draft") && (
                <button onClick={() => edit(true)}>
                  {active ? "Изменить заявку" : "Редактировать черновик"}
                </button>
              )}
              {application.status === "draft" && !closed && (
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
              {application.status === "accepted" && (
                <button
                  className="primary"
                  onClick={() => cmd("participation", { result: "confirmed" })}
                >
                  Подтвердить участие
                </button>
              )}
              {["accepted", "confirmed"].includes(application.status) && (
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
              <p>Приём до {date(context.deadline, context.timezone)}</p>
            </section>
          )}
          {committee && active && application.pending && (
            <section className="panel stack">
              <h2>Правка после срока</h2>
              {rid !== application.pending ? (
                <button onClick={() => view(application.pending!)}>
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
              {application.assignments?.map((reviewerAssignment, index) => (
                <p key={index}>
                  {who(reviewerAssignment.user)} ·{" "}
                  {reviewerAssignment.active
                    ? "Назначен"
                    : reviewerAssignment.reason || "Закрыто"}
                </p>
              ))}
              {active && (
                <>
                  <select
                    aria-label="Рецензент"
                    value={person}
                    onChange={(event) => pick(event.target.value)}
                  >
                    <option value="">Выберите рецензента</option>
                    {Object.entries(context.reviewers).map(([id, name]) => (
                      <option
                        key={id}
                        value={id}
                        disabled={application.conflicts?.includes(id)}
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
                onChange={(event) => explain(event.target.value)}
              />
              <button
                className="danger"
                disabled={!reason.trim() || (committee && !person)}
                onClick={() =>
                  cmd(
                    "recusals",
                    { reviewerId: committee ? person : context.user, reason },
                    "Отвод сохранён",
                  )
                }
              >
                {committee ? "Отвести рецензента" : "Заявить самоотвод"}
              </button>
            </section>
          )}
          {active && reviewAllowed && rid === application.current && (
            <section className="panel stack">
              <h2>Ваша рецензия</h2>
              {context.criteria.map((criterion) => (
                <label key={criterion}>
                  {criterion}
                  <select
                    aria-label={criterion}
                    value={scores[criterion] || ""}
                    onChange={(event) =>
                      setScores({
                        ...scores,
                        [criterion]: Number(event.target.value),
                      })
                    }
                  >
                    <option value="">Выберите оценку</option>
                    {[1, 2, 3, 4, 5].map((score) => (
                      <option key={score}>{score}</option>
                    ))}
                  </select>
                </label>
              ))}
              <textarea
                value={why}
                onChange={(event) => justify(event.target.value)}
                placeholder="Обоснование"
              />
              <button
                className="primary"
                disabled={
                  !why.trim() ||
                  !context.criteria.every((criterion) => scores[criterion])
                }
                onClick={() =>
                  cmd("reviews", { revisionId: rid, scores, rationale: why })
                }
              >
                Сохранить рецензию
              </button>
            </section>
          )}
          {application.reviews?.map((review, index) => (
            <section className="panel stack" key={index}>
              <h3>
                {who(review.user)} · версия{" "}
                {application.revisions.findIndex(
                  (revision) => revision.id === review.revisionId,
                ) + 1}
              </h3>
              {application.conflicts?.includes(review.user) && (
                <em>Отвод · оценка не учитывается</em>
              )}
              {Object.entries(review.scores).map(([criterion, score]) => (
                <p key={criterion}>
                  {criterion} · {score}/5
                </p>
              ))}
              <p>{review.rationale}</p>
            </section>
          ))}
          {committee &&
            active &&
            rid === application.current &&
            !application.pending && (
              <section className="panel stack">
                <h2>Решение ПК</h2>
                <textarea
                  value={feedback}
                  onChange={(event) => report(event.target.value)}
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
          {!!application.outbox?.length && (
            <section className="panel stack">
              <h3>Доставка в ядро</h3>
              {application.outbox.map((outboxEntry, index) => (
                <p key={index}>
                  {events[outboxEntry.type] || outboxEntry.type} ·{" "}
                  {outboxEntry.sent
                    ? "Доставлено"
                    : outboxEntry.error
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
