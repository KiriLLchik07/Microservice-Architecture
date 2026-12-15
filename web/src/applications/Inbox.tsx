import { useState } from "react";
import {
  RefreshCw,
  FileText,
  Clock3,
  Plus,
  Search,
  ChevronRight,
} from "lucide-react";
import { Item, Edition, names, date } from "../api";

export function Inbox({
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
    (application) =>
      (!filter || application.status === filter) &&
      [application.title, ctx.authors[application.owner], application.id]
        .join(" ")
        .toLowerCase()
        .includes(query.toLowerCase()),
  );
  if (ctx.roles.includes("support"))
    return (
      <section className="panel">
        <h2>Поиск заявки</h2>
        <form
          onSubmit={(event) => {
            event.preventDefault();
            open(query);
          }}
        >
          <input
            placeholder="ID заявки"
            value={query}
            required
            onChange={(event) => search(event.target.value)}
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
              onChange={(event) => search(event.target.value)}
            />
          </label>
          <select
            aria-label="Статус"
            value={filter}
            onChange={(event) => set(event.target.value)}
          >
            <option value="">Все статусы</option>
            {Object.entries(names).map(([statusCode, statusName]) => (
              <option key={statusCode} value={statusCode}>
                {statusName}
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
          {rows.map((application) => (
            <button key={application.id} onClick={() => open(application.id)}>
              <div className="file">
                <FileText size={21} />
              </div>
              <div className="grow">
                <h3>{application.title}</h3>
                <p>
                  {ctx.authors[application.owner]} ·{" "}
                  {date(application.updated, ctx.timezone)}
                </p>
              </div>
              <span className={"tag " + application.status}>
                {application.pending
                  ? "Правка у ПК"
                  : names[application.status]}
              </span>
              <ChevronRight size={19} />
            </button>
          ))}
        </div>
      )}
    </>
  );
}
