import { useState } from "react";
import { Send, Save, ArrowLeft } from "lucide-react";
import {
  api,
  Content,
  fields,
  Edition,
  Run,
  root,
  Detail,
  Problem,
} from "../api";

export type ApplicationProps = {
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
}: Omit<ApplicationProps, "data"> & { data?: Detail }) {
  const [form, set] = useState({ ...defaults, ...data?.content });
  const [errors, mark] = useState<Record<string, string>>({});
  const [saved, remember] = useState(data);
  const revise = saved?.status === "submitted";
  const closed = new Date(ctx.deadline) <= new Date();
  function field(fieldName: keyof Content, multi = false, options?: string[]) {
    const attr = {
      value: String(form[fieldName] ?? ""),
      "aria-invalid": !!errors[fieldName],
      onChange: (
        event: React.ChangeEvent<
          HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement
        >,
      ) => {
        set({
          ...form,
          [fieldName]:
            fieldName === "duration"
              ? event.target.value
                ? Number(event.target.value)
                : null
              : event.target.value,
        });
        mark({ ...errors, [fieldName]: "" });
      },
    };
    return (
      <label>
        {fields[fieldName]}
        {options ? (
          <select {...attr}>
            {options.map((option) => (
              <option key={option}>{option}</option>
            ))}
          </select>
        ) : multi ? (
          <textarea {...attr} rows={fieldName === "abstract" ? 5 : 3} />
        ) : (
          <input
            {...attr}
            type={fieldName === "duration" ? "number" : "text"}
            min={5}
            max={180}
            maxLength={fieldName === "title" ? 180 : undefined}
          />
        )}
        {errors[fieldName] && <em>{errors[fieldName]}</em>}
      </label>
    );
  }
  async function save(submit: boolean) {
    try {
      const { hasFile, ...body } = form;
      if (hasFile && body.attachment === undefined && saved) {
        const response = await fetch(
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
        if (!response.ok)
          throw new Problem(
            "Не удалось получить вложение. Попробуйте ещё раз.",
          );
        body.attachment = await response.text();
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
    } catch (error) {
      if (error instanceof Problem) mark(error.errors);
      throw error;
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
        onSubmit={(event) => {
          event.preventDefault();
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
                onChange={(event) => {
                  if (event.target.value)
                    set({
                      ...form,
                      coauthors: [...form.coauthors, event.target.value],
                    });
                }}
              >
                <option value="">Добавить соавтора</option>
                {Object.entries(ctx.authors)
                  .filter(
                    ([userId]) =>
                      userId !== ctx.user && !form.coauthors.includes(userId),
                  )
                  .map(([userId, userName]) => (
                    <option key={userId} value={userId}>
                      {userName}
                    </option>
                  ))}
              </select>
            </label>
            <div className="row">
              {form.coauthors.map((userId) => (
                <button
                  type="button"
                  key={userId}
                  onClick={() =>
                    set({
                      ...form,
                      coauthors: form.coauthors.filter(
                        (coauthorId) => coauthorId !== userId,
                      ),
                    })
                  }
                >
                  {ctx.authors[userId]} ×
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
                  onChange={(event) => {
                    const file = event.target.files?.[0];
                    if (file)
                      run(async () => {
                        if (file.size > 65536)
                          throw new Problem("Выберите файл меньше 64 КБ");
                        let attachment;
                        try {
                          attachment = new TextDecoder("utf-8", {
                            fatal: true,
                          }).decode(await file.arrayBuffer());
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
