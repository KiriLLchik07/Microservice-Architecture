import React, { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import { ArrowLeft, ArrowUpRight, LogOut, X } from "lucide-react";
import { api, Person, Edition, Run, root, Detail, Item, names } from "./api";
import { Inbox } from "./inbox";
import { Office } from "./office";
import { Public } from "./program";
import { Application, Editor } from "./detail";
import { Login, Brand } from "./login";
import "@fontsource-variable/manrope";
import "./style.css";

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
    return c;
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
        const edition = await reload(id);
        setUser(me);
        if (edition.roles.includes("organizer")) go("office");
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
                          const edition = await reload(id);
                          nav(
                            edition.roles.includes("organizer")
                              ? "office"
                              : "home",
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
