export type Person = {
  id: string;
  name: string;
  editions: { id: string; name: string }[];
};
export type Edition = {
  user: string;
  name: string;
  roles: string[];
  editionId: string;
  timezone: string;
  deadline: string;
  criteria: string[];
  reviewers: Record<string, string>;
  authors: Record<string, string>;
};
export type Content = {
  title: string;
  abstract: string;
  audience: string;
  benefit: string;
  format: string;
  language: string;
  duration: number | null;
  coauthors: string[];
  committeeNotes: string;
  publicDescription: string;
  hasFile?: boolean;
  attachment?: string;
};
export type Item = {
  id: string;
  owner: string;
  title: string;
  status: string;
  current: string;
  pending: string | null;
  updated: string;
  version: number;
  view: string;
};
export type Detail = Item & {
  content: Content;
  revisions: { id: string; content: Content; status: string; at: string }[];
  decision?: { result: string; feedback: string };
  messages: {
    fromSpeaker: boolean;
    by?: string;
    text: string;
    at: string;
    audience: string;
    revisionId: string;
  }[];
  reviews?: {
    user: string;
    scores: Record<string, number>;
    rationale: string;
    revisionId: string;
  }[];
  assignments?: { user: string; active: boolean; reason?: string }[];
  conflicts?: string[];
  outbox?: { type: string; sent: boolean; error: string; attempts: number }[];
};
export type Talk = {
  id: string;
  title: string;
  authors: string[];
  description: string;
  slot: string;
};
export type Operations = {
  talks: {
    id: string;
    status: string;
    public: Talk | null;
    speaker: string;
    slot: string | null;
    history: { type: string }[];
  }[];
  letters: {
    id: string;
    recipient: string;
    subject: string;
    sent: boolean;
    error: string;
    attempts: number;
  }[];
};
export const root = "/v1/applications";
export const events: Record<string, string> = {
  ApplicationSubmitted: "Заявка подана",
  ApplicationWithdrawn: "Заявка отозвана",
  SpeakerQuestionPosted: "Отправлен вопрос спикеру",
  DecisionRecorded: "Комитет принял решение",
  ParticipationConfirmed: "Спикер подтвердил участие",
  ParticipationDeclined: "Спикер отказался от участия",
};
export const names: Record<string, string> = {
  draft: "Черновик",
  submitted: "На рассмотрении",
  accepted: "Принят",
  rejected: "Отклонён",
  confirmed: "Участие подтверждено",
  declined: "Отказ от участия",
  withdrawn: "Отозван",
};
export const fields: Record<string, string> = {
  login: "Логин",
  password: "Пароль",
  name: "Имя и фамилия",
  editionId: "Выпуск",
  title: "Название доклада",
  abstract: "Тезисы",
  benefit: "Польза для слушателей",
  audience: "Аудитория",
  format: "Формат",
  language: "Язык",
  duration: "Длительность, мин",
  coauthors: "Соавторы",
  publicDescription: "Описание для программы",
  committeeNotes: "Материалы для ПК",
  attachment: "Вложение",
  feedback: "Обратная связь",
  rationale: "Обоснование",
  reason: "Причина",
  text: "Сообщение",
};
export function date(timestamp: string, zone: string) {
  return new Date(timestamp).toLocaleString("ru-RU", {
    day: "numeric",
    month: "long",
    hour: "2-digit",
    minute: "2-digit",
    timeZone: zone,
    timeZoneName: "short",
  });
}
export class Problem extends Error {
  constructor(
    message: string,
    public errors: Record<string, string> = {},
  ) {
    super(message);
  }
}
const pending = new Map<string, string>();
export async function api<Result = unknown>(
  path: string,
  body?: unknown,
  version?: number,
  method = body === undefined ? "GET" : "POST",
): Promise<Result> {
  const headers: Record<string, string> = {};
  const token = sessionStorage.getItem("session");
  if (token) headers.Authorization = "Bearer " + token;
  const data = JSON.stringify(body);
  const signature = [path, method, version, data].join("|");
  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    if (path.startsWith(root)) {
      const key = pending.get(signature) || crypto.randomUUID();
      headers["Idempotency-Key"] = key;
      pending.set(signature, key);
    }
    if (version) headers["If-Match"] = String(version);
  }
  const response = await fetch(path, { headers, method, body: data }).catch(
    () => {
      throw new Problem(
        "Сервер недоступен. Проверьте подключение и повторите запрос.",
      );
    },
  );
  if (response.status < 500) pending.delete(signature);
  if (!response.ok) {
    const detail = (await response.json().catch(() => ({}))).detail;
    if (response.status === 401 && token) {
      sessionStorage.removeItem("session");
      location.reload();
    }
    if (detail && typeof detail === "object") {
      const errors: Record<string, string> = Array.isArray(detail)
        ? Object.fromEntries(
            detail.map((issue) => [
              issue.loc.at(-1),
              "Проверьте значение и длину поля",
            ]),
          )
        : detail;
      throw new Problem(
        Object.keys(errors)
          .map((field) => fields[field] || field)
          .join(", ") + " — проверьте поля",
        errors,
      );
    }
    throw new Problem(detail || "Сервис недоступен. Повторите запрос позже.");
  }
  if (path.endsWith("/file")) {
    const url = URL.createObjectURL(await response.blob());
    const link = document.createElement("a");
    link.href = url;
    link.download = "committee.txt";
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
    return undefined as Result;
  }
  return response.json();
}
export type Run = (
  action: () => Promise<unknown>,
  success?: string,
) => Promise<void>;
