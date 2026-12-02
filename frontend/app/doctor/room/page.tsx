"use client";
import { useState } from "react";
import Link from "next/link";
import { usePortalSession } from "@/lib/auth";
import { Ticket, useFeed, useCommand } from "@/lib/dispatch";

export default function RoomDesk() {
  const session = usePortalSession();
  const allowed = session?.role === "room";
  const shifts = useFeed<{room:string;id:number}[]>(allowed ? "/dispatch/my-shifts" : null);
  const [choice, choose] = useState<number | null>(() =>
    typeof window === "undefined" ? null : Number(new URLSearchParams(window.location.search).get("shift")));
  const shift = shifts.data?.find(s=>s.id===choice) ?? shifts.data?.[0];
  const path = shift ? `/dispatch/shifts/${shift.id}` : null;
  const queue = useFeed<Ticket[]>(allowed ? path : null);
  const cmd = useCommand();
  const active = queue.data?.find(p => ["called","consulting"].includes(p.status));
  const waiting = queue.data?.filter(p => p.status==="waiting");
  const button = "rounded-lg bg-blue-700 px-5 py-2 font-bold text-white disabled:opacity-40";
  if (!allowed) return <main className="p-8"><Link href="/login/room" className="text-blue-700 underline">Đăng nhập phòng khám</Link></main>;
  return <main lang="vi" className="mx-auto max-w-2xl space-y-5 p-6"><h1 className="text-3xl font-bold">Hàng phòng khám</h1>
    <label>Ca của tôi <select className="rounded border p-2" value={shift?.id ?? ""} onChange={e=>{
      choose(Number(e.target.value)); window.history.replaceState(null, "", "?shift="+e.target.value);
    }}>
      {shifts.data?.map(s=><option key={s.id} value={s.id}>{s.room} · ca {s.id}</option>)}</select></label>
    {shifts.data?.length===0 && <p>Chưa được phân ca.</p>}
    {active && <section className="space-y-3 rounded-xl bg-blue-50 p-5"><h2 className="font-bold">Phiếu #{active.number} · {active.status==="called"?"Đã gọi":"Đang khám"}</h2>
      <button className={button} disabled={cmd.busy} onClick={()=>void cmd.send(`${path}/tickets/${active.id}/${active.status==="called"?"start":"complete"}`,{},()=>queue.refresh())}>
        {active.status==="called"?"Bắt đầu khám":"Hoàn tất khám"}</button></section>}
    <h2 className="text-xl font-semibold">Đang chờ</h2>
    <ul>{waiting?.map(p=><li key={p.id} className="border-b py-2">Phiếu #{p.number} · {p.service}</li>)}</ul>
    <button className={button} disabled={cmd.busy || !!active || !waiting?.length} onClick={()=>void cmd.send(path+"/call",{},()=>queue.refresh())}>Gọi tiếp</button>
    <p role="status">{cmd.message || queue.error || shifts.error}</p></main>;
}
