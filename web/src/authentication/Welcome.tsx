import { useState } from "react";
import { Run } from "../api";
import { Brand } from "./Brand";
import { LoginForm } from "./LoginForm";
import { RegistrationForm } from "../registration/RegistrationForm";
export function Welcome({
  run,
  onProgram,
}: {
  run: Run;
  onProgram: () => void;
}) {
  const [mode, setMode] = useState<"demo" | "login" | "register">("demo");
  const demo = mode === "demo",
    register = mode === "register";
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
          {Array.from({ length: 35 }, (_, lineIndex) => (
            <path
              key={lineIndex}
              d={`M-12 ${200 + 6 * lineIndex} Q145 ${25 + 7 * lineIndex} 278 ${175 + 5 * lineIndex} T665 ${77 + 6 * lineIndex}`}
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
            {[53, 75, 97, 119].map((verticalOffset) => (
              <path
                key={verticalOffset}
                d={`M62 ${verticalOffset}h29 M117 ${verticalOffset}h27`}
                strokeWidth="6"
              />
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

          {register ? (
            <RegistrationForm run={run} />
          ) : (
            <LoginForm run={run} demo={demo} />
          )}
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
