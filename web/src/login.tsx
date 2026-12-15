import {
  ArrowRight,
  Mic2,
  ClipboardCheck,
  BookOpen,
  CalendarDays,
  Headphones,
  AudioLines,
} from "lucide-react";
import { useState } from "react";
import { api, Run } from "./api";
export function Brand() {
  return (
    <span className="brand">
      <AudioLines size={30} strokeWidth={2.7} />
      Трибуна
    </span>
  );
}
const roles = [
  {
    title: "Спикер",
    users: [
      ["anna", "Анна Лебедева"],
      ["ivan", "Иван Орлов"],
    ],
    icon: Mic2,
  },
  {
    title: "Комитет",
    users: [
      ["maria", "Мария Волкова"],
      ["daria", "Дарья Власова"],
      ["max", "Максим Котов · Урал"],
    ],
    icon: ClipboardCheck,
  },
  {
    title: "Рецензент",
    users: [
      ["oleg", "Олег Соколов"],
      ["lena", "Елена Миронова"],
    ],
    icon: BookOpen,
  },
  {
    title: "Организатор",
    users: [["pavel", "Павел Смирнов"]],
    icon: CalendarDays,
  },
  { title: "Поддержка", users: [["vera", "Вера Белова"]], icon: Headphones },
];
export function Login({ run, onProgram }: { run: Run; onProgram: () => void }) {
  const [mode, setMode] = useState<"demo" | "login" | "register">("demo");
  const demo = mode === "demo",
    register = mode === "register";
  const [role, setRole] = useState(0),
    [login, setUser] = useState("anna");
  return (
    <main className="welcome">
      <section className="poster">
        <Brand />
        <div className="intro">
          <small>КОНФЕРЕНЦИИ ДЛЯ РАЗРАБОТЧИКОВ</small>
          <h1>
            От идеи
            <br />
            до сцены<span>.</span>
          </h1>
          <p>
            Подавайте доклады, обсуждайте их с комитетом и собирайте программу
            конференции.
          </p>
        </div>
        <svg className="art" viewBox="0 0 640 360" aria-hidden="true">
          <circle cx="437" cy="170" r="137" fill="#ffab70" />
          <path d="M0 308L640 56V366H0" fill="#7162ff" />
          {Array.from({ length: 35 }, (_, i) => (
            <path
              key={i}
              d={`M-12 ${200 + 6 * i} Q145 ${25 + 7 * i} 278 ${175 + 5 * i} T665 ${77 + 6 * i}`}
              stroke="#dbd6ff"
              strokeWidth="1.45"
              fill="none"
            />
          ))}
          <g
            transform="translate(332,47) rotate(-23 100 130)"
            stroke="#19173e"
            strokeWidth="9"
          >
            <rect
              x="61"
              y="12"
              width="82"
              height="159"
              rx="41"
              fill="#e1ff80"
            />
            <path
              d="M34 113V134A68 68 0 0 0 170 134V113M102 203V282M43 282H161"
              strokeLinecap="round"
              fill="none"
            />
            {[53, 75, 97, 119].map((y) => (
              <path key={y} d={`M62 ${y}h29 M117 ${y}h27`} strokeWidth="6" />
            ))}
          </g>
          <path
            fill="#e1ff80"
            d="M206 82l9 32 31 9-31 9-9 31-9-31-31-9 31-9zM560 203l6 20 20 6-20 6-6 20-6-20-20-6 20-6z"
          />
        </svg>
      </section>
      <section className="signin">
        <div>
          <small>{demo ? "ДЕМО-ДОСТУП" : "ЛИЧНЫЙ КАБИНЕТ"}</small>
          <h2>{register ? "Регистрация спикера" : "Вход в кабинет"}</h2>
          <p>
            {demo
              ? "Выберите роль и участника конференции."
              : register
                ? "Выберите выпуск для подачи доклада."
                : "Введите логин и пароль от кабинета."}
          </p>
          {demo && (
            <div className="roles">
              {roles.map(({ title, icon: Icon, users }, i) => (
                <button
                  key={title}
                  aria-pressed={i === role}
                  onClick={() => {
                    setRole(i);
                    setUser(users[0][0]);
                  }}
                >
                  <Icon size={18} />
                  {title}
                </button>
              ))}
            </div>
          )}
          <form
            key={mode}
            onSubmit={(e) => {
              e.preventDefault();
              const data = Object.fromEntries(
                new FormData(e.currentTarget).entries(),
              );
              run(async () => {
                const r = await api<{ token: string }>(
                  register ? "/core/register" : "/core/login",
                  demo ? { login, password: data.password } : data,
                );
                sessionStorage.setItem("session", r.token);
                location.reload();
              });
            }}
          >
            {register && (
              <>
                <label>
                  Имя и фамилия
                  <input
                    name="name"
                    autoComplete="name"
                    required
                    minLength={2}
                    maxLength={100}
                  />
                </label>
                <label>
                  Конференция
                  <select name="editionId">
                    <option value="siberia">Сибирь · 2027</option>
                    <option value="ural">Урал · 2027</option>
                  </select>
                </label>
              </>
            )}
            {demo ? (
              <label>
                Участник
                <select value={login} onChange={(e) => setUser(e.target.value)}>
                  {roles[role].users.map(([id, n]) => (
                    <option key={id} value={id}>
                      {n}
                    </option>
                  ))}
                </select>
              </label>
            ) : (
              <label>
                Логин
                <input
                  name="login"
                  autoComplete="username"
                  required
                  maxLength={40}
                  pattern={
                    register ? "[a-zA-Z][a-zA-Z0-9_\\-]{2,39}" : undefined
                  }
                  title="От 3 до 40 символов. Начните с латинской буквы, далее можно использовать цифры, дефис и подчёркивание."
                  placeholder={register ? "Например, speaker_27" : undefined}
                />
              </label>
            )}
            <label>
              Пароль
              <input
                name="password"
                type="password"
                defaultValue={demo ? "demo-talks" : ""}
                minLength={register ? 10 : 1}
                maxLength={256}
                placeholder={register ? "Минимум 10 символов" : undefined}
                autoComplete={register ? "new-password" : "current-password"}
                required
              />
            </label>
            <button className="primary wide">
              {register ? "Создать аккаунт" : "Войти в кабинет"}{" "}
              <ArrowRight size={19} />
            </button>
          </form>
          <div className="auth-links">
            {!demo && (
              <button className="link" onClick={() => setMode("demo")}>
                Демо-доступ
              </button>
            )}
            {mode !== "login" && (
              <button className="link" onClick={() => setMode("login")}>
                Свой аккаунт
              </button>
            )}
            {!register && (
              <button className="link" onClick={() => setMode("register")}>
                Регистрация спикера
              </button>
            )}
          </div>
          <button className="link wide" onClick={onProgram}>
            Открыть программу без входа
          </button>
        </div>
      </section>
    </main>
  );
}
