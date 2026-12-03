"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { portalFetch, usePortalSession } from "@/lib/auth";
import { shiftLabel, ShiftState } from "@/lib/dispatch";

type Room = {code:string; services:string[]; doctor:string|null; state:ShiftState; version:number|null;
  waiting:number; slot:"empty"|"called"|"consulting"; number:number|null; seen:string|null; verified:boolean};
type Floor = {cursor:number; at:string; rooms:Room[]};
const slots = {empty:"Vị trí trống", called:"Đã gọi · giữ chỗ", consulting:"Đang khám"};
function time(value:string) {
  return new Date(value).toLocaleTimeString("vi-VN",{hour12:false});
}

function FloorPlan() {
  const [floor, show] = useState<Floor|null>(null);
  const [connected, connection] = useState(false);
  const [received, arrive] = useState(0);
  const [now, clock] = useState(0);
  const [last, log] = useState<{at:string; displayed:string; action:string}|null>(null);
  useEffect(()=>{
    const controller = new AbortController();
    const {signal} = controller;
    let cursor = 0;
    async function snapshot() {
      const res = await portalFetch("/twin/snapshot",{signal,cache:"no-store"});
      if (!res.ok) throw Error("snapshot");
      const next:Floor = await res.json();
      if (signal.aborted) return;
      cursor = next.cursor;
      show(next); arrive(Date.now()); connection(true);
    }
    async function watch() {
      while (!signal.aborted) {
        try {
          await snapshot();
          const res = await portalFetch("/twin/events?after="+cursor,{signal,cache:"no-store"});
          if (!res.ok || !res.body) throw Error("stream");
          const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
          let buffer = "";
          while (!signal.aborted) {
            const {value,done} = await reader.read();
            if (done) break;
            buffer += value;
            let end;
            while ((end=buffer.indexOf("\n\n"))>=0) {
              const frame = buffer.slice(0,end);
              buffer = buffer.slice(end+2);
              if (!frame.startsWith("data: ")) continue;
              const change = JSON.parse(frame.slice(6));
              if (change.cursor !== undefined && change.cursor <= cursor) continue;
              // Reload one consistent floor for all affected rooms, including after a version gap.
              await snapshot();
              const event = change.events?.at(-1);
              if (event && !signal.aborted) log({at:event.at,displayed:new Date().toISOString(),action:event.action});
            }
          }
        } catch {
          if (signal.aborted) return;
          connection(false);
          await new Promise(resolve=>setTimeout(resolve,2000));
        }
      }
    }
    void watch();
    const timer=setInterval(()=>clock(Date.now()),1000);
    return ()=>{controller.abort();clearInterval(timer);};
  },[]);
  const online=connected && now-received < 15000;
  return <main lang="vi" className="min-h-screen bg-slate-100 p-5 text-slate-950 md:p-10">
    <div className="mx-auto max-w-6xl"><Link href="/reception" className="text-teal-800 underline">← Quầy phân phòng</Link>
    <header className="my-7 flex flex-wrap items-end justify-between gap-4"><div><p className="text-sm font-bold uppercase tracking-widest text-teal-800">Điều phối ngoại trú</p>
    <h1 className="text-4xl font-bold">Bản sao số khu khám</h1></div>
    <p role="status">{online?"Đang đồng bộ":floor?"Mất kết nối · cần xác minh":"Đang kết nối…"}{floor && " · "+time(floor.at)}</p></header>
    <section aria-label="Sơ đồ mặt bằng mẫu" className="rounded-2xl border-2 border-slate-500 bg-white p-4 md:p-7">
    <div className="grid gap-4 md:grid-cols-3">{floor?.rooms.map(r=>{
      const fresh=online && r.verified && !!r.seen && Date.parse(floor.at)-Date.parse(r.seen)+Math.max(0,now-received)<45000;
      return <article key={r.code} className="relative rounded-t-xl border-2 border-b-8 border-slate-400 p-4">
        <header className="flex items-baseline justify-between"><h2 className="text-3xl font-bold">{r.code}</h2><span>{shiftLabel[r.state]}</span></header>
        <p>{r.services.join(", ")}</p><p className="mb-4 text-sm text-slate-600">{r.doctor ?? "Chưa có người trực"}</p>
        <p className="rounded bg-teal-50 p-3 font-semibold">{slots[r.slot]} {r.number!==null && "#"+r.number}</p>
        <p className="my-3"><strong>{r.waiting}</strong> lượt chờ theo phân phòng</p>
        <p className={fresh?"text-teal-800":"text-amber-800"}>{fresh?"Đã xác minh":"Cần xác minh"}</p>
        <small>Tín hiệu máy phòng · {r.seen?time(r.seen):"Chưa nhận"}</small>
      </article>})}</div>
    <div className="my-4 border-y border-dashed bg-slate-50 py-3 text-center text-sm tracking-widest">HÀNH LANG KHU KHÁM</div>
    <div className="mx-auto w-fit rounded border-2 border-teal-800 bg-teal-50 px-8 py-3 font-semibold">Quầy tiếp nhận</div></section>
    <p className="mt-4 text-sm">Số chờ gồm các lượt đã phân phòng. Nhân viên xác nhận người bệnh có mặt khi bắt đầu khám.</p>
    {last && <p className="mt-2 text-xs text-slate-600">Sự kiện {last.action} · máy chủ {last.at.slice(11,23)} UTC · quầy nhận {last.displayed.slice(11,23)} UTC</p>}
    </div></main>;
}
export default function TwinPage() {
  const session=usePortalSession();
  return session?.role==="reception"?<FloorPlan/>:<main className="p-8"><Link href="/login/reception" className="underline">Đăng nhập quầy tiếp nhận để xem bản sao số</Link></main>;
}
