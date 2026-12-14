import React, { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  ArrowLeft,
  ArrowUpRight,
  CalendarDays,
  ChevronRight,
  Clock3,
  FileText,
  LogOut,
  Plus,
  RefreshCw,
  Search,
  X,
} from "lucide-react";
import {
  api,
  Person,
  Edition,
  Run,
  root,
  Detail,
  Item,
  Operations,
  Talk,
  date,
  names,
  events,
} from "./api";
import { Application, Editor } from "./detail";
import { Login, Brand } from "./login";
import "@fontsource-variable/manrope";
import "./style.css";

function Public({ id, run }: { id: string; run: Run }) {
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

function Office({
  ctx: c,
  run,
  reload,
}: {
  ctx: Edition;
  run: Run;
  reload: () => Promise<void>;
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

function Inbox({
  list,
  ctx,
  open,
  create,
  refresh,
}: {
  list: Item[];
  ctx: Edition;
  open: (id: string) => void;
  create: () => void;
  refresh: () => void;
}) {
  const [filter, set] = useState(""),
    [query, search] = useState("");
  const closed = Date.now() >= Date.parse(ctx.deadline);
  const rows = list.filter(
    (a) =>
      (!filter || a.status === filter) &&
      [a.title, ctx.authors[a.owner], a.id]
        .join(" ")
        .toLowerCase()
        .includes(query.toLowerCase()),
  );
  if (ctx.roles.includes("support"))
    return (
      <section className="panel">
        <h2>Поиск заявки</h2>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            open(query);
          }}
        >
          <input
            placeholder="ID заявки"
            value={query}
            required
            onChange={(e) => search(e.target.value)}
          />
          <button>Найти по ID</button>
        </form>
      </section>
    );
  return (
    <>
      <div className="hero">
        <div>
          <small>{closed ? "ПРИЁМ ЗАВЕРШЁН" : "ПРИЁМ ОТКРЫТ"}</small>
          <h1>
            {ctx.roles.includes("chair")
              ? "Очередь комитета"
              : ctx.roles.includes("reviewer")
                ? "Рецензирование"
                : "Мои заявки"}
          </h1>
          <p>
            <Clock3 size={17} /> До {date(ctx.deadline, ctx.timezone)}
          </p>
        </div>
        {ctx.roles.includes("speaker") && !closed && (
          <button onClick={create}>
            <Plus size={19} />
            Новая заявка
          </button>
        )}
      </div>
      <div className="tools">
        <div className="row">
          <label className="search">
            <Search size={18} />
            <input
              aria-label="Поиск"
              placeholder="Найти доклад"
              value={query}
              onChange={(e) => search(e.target.value)}
            />
          </label>
          <select
            aria-label="Статус"
            value={filter}
            onChange={(e) => set(e.target.value)}
          >
            <option value="">Все статусы</option>
            {Object.entries(names).map(([v, n]) => (
              <option key={v} value={v}>
                {n}
              </option>
            ))}
          </select>
        </div>
        <button onClick={refresh}>
          <RefreshCw size={16} />
          Обновить
        </button>
      </div>
      {rows.length === 0 ? (
        <div className="empty">
          <FileText size={32} />
          <h3>{list.length ? "Ничего не найдено" : "Здесь пока нет заявок"}</h3>
          <p>
            {list.length
              ? "Измените запрос или статус."
              : ctx.roles.includes("reviewer")
                ? "Здесь появятся назначенные доклады."
                : "Сохранённые черновики и поданные доклады появятся здесь."}
          </p>
        </div>
      ) : (
        <div className="list">
          {rows.map((a) => (
            <button key={a.id} onClick={() => open(a.id)}>
              <div className="file">
                <FileText size={21} />
              </div>
              <div className="grow">
                <h3>{a.title}</h3>
                <p>
                  {ctx.authors[a.owner]} · {date(a.updated, ctx.timezone)}
                </p>
              </div>
              <span className={"tag " + a.status}>
                {a.pending ? "Правка у ПК" : names[a.status]}
              </span>
              <ChevronRight size={19} />
            </button>
          ))}
        </div>
      )}
    </>
  );
}

function App() {
  const [user, setUser] = useState<Person>(),
    [ctx, setCtx] = useState<Edition>(),
    [list, setList] = useState<Item[]>([]),
    [detail, show] = useState<Detail>();
  const [page, go] = useState("home"),
    [guest, publicId] = useState("siberia"),
    [busy, setBusy] = useState(false),
    [notice, notify] = useState<{ bad: boolean; text: string }>();
  const run: Run = async (f, success) => {
    setBusy(true);
    notify(undefined);
    try {
      await f();
      if (success) notify({ bad: false, text: success });
    } catch (e) {
      notify({ bad: true, text: (e as Error).message });
    } finally {
      setBusy(false);
    }
  };
  useEffect(() => {
    if (!notice || notice.bad) return;
    const id = setTimeout(() => notify(undefined), 3500);
    return () => clearTimeout(id);
  }, [notice]);
  async function reload(id: string) {
    const c = await api<Edition>("/core/editions/" + id);
    const rows =
      c.roles.includes("organizer") || c.roles.includes("support")
        ? []
        : await api<Item[]>(root + "?editionId=" + id);
    setCtx(c);
    setList(rows);
  }
  function nav(p: string) {
    notify(undefined);
    go(p);
    window.scrollTo(0, 0);
  }
  const home = () => {
    if (ctx) run(() => reload(ctx.editionId));
    nav(ctx?.roles.includes("organizer") ? "office" : "home");
  };
  useEffect(() => {
    if (sessionStorage.getItem("session"))
      run(async () => {
        const me = await api<Person>("/core/me");
        const id = me.editions[0].id;
        await reload(id);
        setUser(me);
        if (me.id === "pavel") go("office");
      });
  }, []);
  async function open(id: string) {
    const a = await api<Detail>(root + "/" + encodeURIComponent(id));
    show(a);
    nav("detail");
  }
  const signed = user && ctx;
  return (
    <>
      <div inert={busy} aria-busy={busy}>
        {!signed && page !== "program" ? (
          <Login run={run} onProgram={() => nav("program")} />
        ) : (
          <>
            <header>
              <div className="bar">
                <button
                  className="plain"
                  onClick={() => (signed ? home() : nav("home"))}
                >
                  <Brand />
                </button>
                {signed ? (
                  <>
                    <nav>
                      {!ctx.roles.includes("organizer") && (
                        <button
                          className={
                            page !== "office" && page !== "program"
                              ? "active"
                              : ""
                          }
                          onClick={home}
                        >
                          Заявки
                        </button>
                      )}
                      {(ctx.roles.includes("coordinator") ||
                        ctx.roles.includes("organizer")) && (
                        <button
                          className={page === "office" ? "active" : ""}
                          onClick={() => nav("office")}
                        >
                          Подготовка
                        </button>
                      )}
                      <button
                        className={page === "program" ? "active" : ""}
                        onClick={() => nav("program")}
                      >
                        Программа
                      </button>
                    </nav>
                    <select
                      aria-label="Выпуск"
                      value={ctx.editionId}
                      onChange={(e) => {
                        const id = e.target.value;
                        run(async () => {
                          await reload(id);
                          nav(
                            ctx.roles.includes("organizer") ? "office" : "home",
                          );
                        });
                      }}
                    >
                      {user.editions.map((e) => (
                        <option value={e.id} key={e.id}>
                          {e.name}
                        </option>
                      ))}
                    </select>
                    <span className="profile">{user.name}</span>
                    <button
                      aria-label="Выйти"
                      title="Выйти"
                      className="plain"
                      onClick={() =>
                        run(async () => {
                          try {
                            await api("/core/logout", {});
                          } finally {
                            sessionStorage.removeItem("session");
                            location.reload();
                          }
                        })
                      }
                    >
                      <LogOut size={20} />
                    </button>
                  </>
                ) : (
                  <>
                    <select
                      aria-label="Выпуск"
                      value={guest}
                      onChange={(e) => publicId(e.target.value)}
                    >
                      <option value="siberia">Сибирь · 2027</option>
                      <option value="ural">Урал · 2027</option>
                    </select>
                    <button onClick={() => nav("home")}>Войти</button>
                  </>
                )}
              </div>
            </header>
            <main className="body">
              {page === "program" && (
                <Public id={ctx?.editionId || guest} run={run} />
              )}
              {ctx && page === "home" && (
                <Inbox
                  list={list}
                  ctx={ctx}
                  open={(id) => run(() => open(id))}
                  create={() => nav("new")}
                  refresh={home}
                />
              )}
              {ctx && page === "new" && (
                <Editor ctx={ctx} run={run} refresh={open} back={home} />
              )}
              {ctx &&
                page === "detail" &&
                detail &&
                (detail.view ? (
                  <Application
                    key={detail.id + ":" + detail.version}
                    data={detail}
                    ctx={ctx}
                    run={run}
                    refresh={open}
                    back={home}
                  />
                ) : (
                  <section className="panel">
                    <button onClick={home}>
                      <ArrowLeft />
                      Назад
                    </button>
                    <p>
                      {detail.id} · {names[detail.status]}
                    </p>
                  </section>
                ))}
              {ctx && page === "office" && (
                <Office
                  key={ctx.editionId}
                  ctx={ctx}
                  run={run}
                  reload={() => reload(ctx.editionId)}
                />
              )}
              <footer>
                Трибуна · Отбор докладов
                <a href="/docs" target="_blank" rel="noreferrer">
                  Документация API <ArrowUpRight size={15} />
                </a>
              </footer>
            </main>
          </>
        )}
      </div>
      {busy && <div role="status" className="progress" />}
      {notice && (
        <div role="alert" className={"toast " + (notice.bad ? "bad" : "")}>
          {notice.text}
          <button
            className="plain"
            onClick={() => notify(undefined)}
            aria-label="Закрыть"
          >
            <X size={18} />
          </button>
        </div>
      )}
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
