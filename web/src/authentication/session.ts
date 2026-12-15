import { api, Run } from "../api";
import type { FormEvent } from "react";

export function submitCredentials(
  event: FormEvent<HTMLFormElement>,
  run: Run,
  path: "/core/login" | "/core/register",
) {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(event.currentTarget).entries());
  run(async () => {
    const { token } = await api<{ token: string }>(path, data);
    sessionStorage.setItem("session", token);
    location.reload();
  });
}
