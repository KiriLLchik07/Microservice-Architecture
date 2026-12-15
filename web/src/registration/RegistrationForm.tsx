import { ArrowRight } from "lucide-react";
import { Run } from "../api";
import { submitCredentials } from "../authentication/session";

export function RegistrationForm({ run }: { run: Run }) {
  return (
    <form onSubmit={(event) => submitCredentials(event, run, "/core/register")}>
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

      <label>
        Логин
        <input
          name="login"
          autoComplete="username"
          required
          maxLength={40}
          pattern={"[a-zA-Z][a-zA-Z0-9_\\-]{2,39}"}
          title="От 3 до 40 символов. Начните с латинской буквы, далее можно использовать цифры, дефис и подчёркивание."
          placeholder="Например, speaker_27"
        />
      </label>
      <label>
        Пароль
        <input
          name="password"
          type="password"
          minLength={10}
          maxLength={256}
          placeholder="Минимум 10 символов"
          autoComplete="new-password"
          required
        />
      </label>
      <button className="primary wide">
        Создать аккаунт <ArrowRight size={19} />
      </button>
    </form>
  );
}
