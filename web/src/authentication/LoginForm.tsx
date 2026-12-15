import { Run } from "../api";
import { submitCredentials } from "./session";

import {
  ArrowRight,
  Mic2,
  ClipboardCheck,
  BookOpen,
  CalendarDays,
  Headphones,
} from "lucide-react";
import { useState } from "react";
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

export function LoginForm({ run, demo }: { run: Run; demo: boolean }) {
  const [role, setRole] = useState(0),
    [login, setUser] = useState("anna");

  return (
    <>
      {demo && (
        <div className="roles">
          {roles.map(({ title, icon: Icon, users }, roleIndex) => (
            <button
              key={title}
              aria-pressed={roleIndex === role}
              onClick={() => {
                setRole(roleIndex);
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
        key={demo ? "demo" : "login"}
        onSubmit={(event) => submitCredentials(event, run, "/core/login")}
      >
        {demo ? (
          <label>
            Участник
            <select
              name="login"
              value={login}
              onChange={(event) => setUser(event.target.value)}
            >
              {roles[role].users.map(([id, userName]) => (
                <option key={id} value={id}>
                  {userName}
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
            />
          </label>
        )}
        <label>
          Пароль
          <input
            name="password"
            type="password"
            defaultValue={demo ? "demo-talks" : ""}
            maxLength={256}
            autoComplete="current-password"
            required
          />
        </label>
        <button className="primary wide">
          Войти в кабинет <ArrowRight size={19} />
        </button>
      </form>
    </>
  );
}
