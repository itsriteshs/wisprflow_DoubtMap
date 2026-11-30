import { useSyncExternalStore } from "react";

type Role = "teacher" | "student";

const pendingTeacher = "doubtmap.v1.teacher.pending";
const temporaryStorage = new Map<string, string>();
const storageKey = (role: Role, code: string) => `doubtmap.v1.${role}.${code}`;

export function makeToken(role: Role): string {
  const bytes = crypto.getRandomValues(new Uint8Array(32));
  const hex = Array.from(bytes, (value) => value.toString(16).padStart(2, "0")).join("");
  return `${role === "teacher" ? "t" : "s"}_${hex}`;
}

function store(role: Role): Storage {
  return role === "teacher" ? window.sessionStorage : window.localStorage;
}

function read(role: Role, key: string): string | null {
  try {
    return temporaryStorage.get(key) ?? store(role).getItem(key);
  } catch {
    return temporaryStorage.get(key) ?? null;
  }
}

function write(role: Role, key: string, value: string) {
  try {
    store(role).setItem(key, value);
    temporaryStorage.delete(key);
  } catch {
    temporaryStorage.set(key, value);
  }
}

function remove(role: Role, key: string) {
  temporaryStorage.delete(key);
  try { store(role).removeItem(key); } catch { /* Only the in-memory credential was available. */ }
}

export function temporarySession(role: Role, code: string) {
  return temporaryStorage.has(storageKey(role, code));
}

export function rememberToken(role: Role, code: string, token: string): void {
  write(role, storageKey(role, code), token);
}

export function storedToken(role: Role, code: string): string | null {
  const token = read(role, storageKey(role, code));
  const expected = role === "teacher" ? /^t_[0-9a-f]{64}$/ : /^s_[0-9a-f]{64}$/;
  return token && expected.test(token) ? token : null;
}

export function removeTeacherToken(code: string): void {
  remove("teacher", storageKey("teacher", code));
}

const subscribe = (notify: () => void) => {
  window.addEventListener("storage", notify);
  return () => window.removeEventListener("storage", notify);
};

export function useStoredToken(role: Role, code: string) {
  return useSyncExternalStore(subscribe, () => storedToken(role, code), () => null);
}

export function readPendingTeacher() {
  return read("teacher", pendingTeacher);
}

export function usePendingTeacher() {
  return useSyncExternalStore(subscribe, readPendingTeacher, () => null);
}

export function rememberPendingTeacher(body: object): void {
  write("teacher", pendingTeacher, JSON.stringify(body));
}

export function clearPendingTeacher(): void {
  remove("teacher", pendingTeacher);
}

export function joiningUrl(origin: string, code: string): string {
  const url = new URL(origin);
  if (!["https:", "http:"].includes(url.protocol) || url.origin !== origin || !/^[A-Z0-9]{8}$/.test(code)) {
    throw new Error("A valid joining link is unavailable.");
  }
  return new URL(`/student/${code}`, url).href;
}
