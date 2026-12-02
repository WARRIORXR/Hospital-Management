"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { apiUrl } from "./api";
import { portalFetch } from "./auth";

export type Ticket = { id: number; number: number; service: string; priority: string; status: string; room?: string };
export type ShiftState = "open" | "paused" | "closed" | "scheduled";
export const shiftLabel = {open:"Đang nhận",paused:"Tạm ngừng",closed:"Hết ca",scheduled:"Chưa mở"};
export type Room = { code: string; services: {code: string; name: string}[]; shift: {id: number; version: number; state: ShiftState} | null };

export function useFeed<T>(path: string | null, publicView = false) {
  const [snapshot, setSnapshot] = useState<{path: string; value: T} | null>(null);
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);
  const refresh = useCallback(() => setRevision(v => v + 1), []);
  useEffect(() => {
    if (!path) return;
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    async function read() {
      const init = {signal: controller.signal, cache: "no-store" as const};
      try {
        const response = publicView ? await fetch(apiUrl(path!), init) : await portalFetch(path!, init);
        if (!response.ok) throw Error("Không đọc được dữ liệu. Kiểm tra phiên đăng nhập và kết nối.");
        const value = await response.json();
        if (!controller.signal.aborted) { setSnapshot({ path: path!, value }); setError(""); }
      } catch (e) {
        if (!controller.signal.aborted) setError(String(e));
      } finally {
        if (!controller.signal.aborted) timer = setTimeout(read, 3000);
      }
    }
    void read();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [path, publicView, revision]);
  return {data: snapshot?.path === path ? snapshot?.value : undefined, error, refresh};
}

export function useCommand() {
  const locked = useRef(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  async function send<T = Ticket>(path: string, body: object, success: (result: T) => void, conflict?: () => void) {
    if (locked.current) return;
    locked.current = true;
    setBusy(true);
    setMessage("");
    try {
      const fingerprint = JSON.stringify([path, body]);
      // Keep only a digest of form values in tab storage, including across a reload.
      const bytes = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(fingerprint));
      const slot = "dispatch:" + Array.from(new Uint8Array(bytes), n => n.toString(16).padStart(2, "0")).join("");
      const key = sessionStorage.getItem(slot) || crypto.randomUUID();
      sessionStorage.setItem(slot, key);
      const response = await portalFetch(path, {method:"POST", headers:{"Content-Type":"application/json"},
        body:JSON.stringify({...body, request_key:key})});
      const result = await response.json();
      if (!response.ok) {
        if (response.status === 409) conflict?.();
        if (response.status < 500) sessionStorage.removeItem(slot);
        throw Error(typeof result.detail === "string" ? result.detail : "Vui lòng kiểm tra thông tin.");
      }
      sessionStorage.removeItem(slot);
      success(result);
    } catch(e) { setMessage(e instanceof Error ? e.message : "Không thể gửi yêu cầu."); }
    finally { locked.current = false; setBusy(false); }
  }
  return {send, busy, message, setMessage};
}
