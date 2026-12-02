"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { portalFetch, usePortalSession } from "@/lib/auth";
import { Ticket, ShiftState, shiftLabel, useFeed, useCommand } from "@/lib/dispatch";

export default function RoomDesk() {
  const session = usePortalSession();
  const allowed = session?.role === "room";
  const shifts = useFeed<{room:string;id:number;version:number;state:ShiftState}[]>(allowed ? "/dispatch/my-shifts" : null);
  const [choice, choose] = useState<number | null>(() =>
    typeof window === "undefined" ? null : Number(new URLSearchParams(window.location.search).get("shift")));
  const shift = shifts.data?.find(s=>s.id===choice) ?? shifts.data?.[0];
  const path = shift ? `/dispatch/shifts/${shift.id}` : null;
  const queue = useFeed<Ticket[]>(allowed ? path : null);
  const cmd = useCommand();
  const [signalMessage, signalStatus] = useState("");
  useEffect(()=>{
    if (!path || !allowed) return;
    const controller=new AbortController();
    const send=()=>portalFetch(path.replace("/dispatch/","/twin/")+"/signal",{method:"POST",signal:controller.signal})
      .then(async r=>{if (!r.ok) throw Error(); const data=await r.json();
        if (!controller.signal.aborted) signalStatus(data.verified?"Đã xác minh":"Cần đối chiếu hàng phòng");})
      .catch(()=>{if (!controller.signal.aborted) signalStatus("Mất tín hiệu máy phòng");});
    void send();
    const timer=setInterval(send,15000);
    return ()=>{controller.abort();clearInterval(timer);};
  },[path,allowed]);
  const [reason,setReason] = useState("");
  function refresh() { queue.refresh(); shifts.refresh(); }
  function exception(p:Ticket, action:"absent"|"requeue") {
    if (!shift || !reason.trim()) return;
    void cmd.send(`/dispatch/exceptions/${p.id}/${action}`, {shift_id:shift.id,version:shift.version,reason},
      ()=>{setReason("");refresh();cmd.setMessage("Đã cập nhật phiếu #"+p.number);},refresh);
  }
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
    {shift && <section className="space-y-3 rounded border p-4"><h2>Trạng thái ca · {shiftLabel[shift.state]}</h2>
      <p>Tín hiệu bản sao số · {signalMessage}</p>
      {shift.state!=="closed" && <button className="underline" onClick={async ()=>{
        try {
          const res=await portalFetch("/twin/shifts/"+shift.id+"/signal?confirm=true",{method:"POST"});
          signalStatus(res.ok?"Đã xác minh":"Chưa xác minh được ca");
        } catch {signalStatus("Mất tín hiệu máy phòng");}
      }}>Tôi đã đối chiếu hàng chờ và người trong phòng</button>}
      {shift.state!=="closed" && shift.state!=="scheduled" && <div className="flex gap-4">
        {(["open","paused","closed"] as const).map(state=><button key={state} className="underline" disabled={cmd.busy || (state==="paused" && shift.state==="paused")}
          onClick={()=>void cmd.send(path+"/state",{state,version:shift.version},()=>{refresh();cmd.setMessage("Đã ghi nhận trạng thái ca.");},refresh)}>
          {{open:"Báo có mặt",paused:"Tạm ngừng",closed:"Đóng ca"}[state]}</button>)}</div>}
    </section>}
    {(active?.status==="called" || queue.data?.some(p=>p.status==="absent")) && <label className="block">Lý do vắng hoặc xếp lại
      <input className="ml-2 rounded border p-2" maxLength={500} value={reason} onChange={e=>setReason(e.target.value)}/></label>}
    {active && <section className="space-y-3 rounded-xl bg-blue-50 p-5"><h2 className="font-bold">Phiếu #{active.number} · {active.status==="called"?"Đã gọi":"Đang khám"}</h2>
      <button className={button} disabled={cmd.busy} onClick={()=>void cmd.send(`${path}/tickets/${active.id}/${active.status==="called"?"start":"complete"}`,{},()=>queue.refresh())}>
        {active.status==="called"?"Bắt đầu khám":"Hoàn tất khám"}</button>
      {active.status==="called" && <button className="ml-3" disabled={!reason.trim() || cmd.busy} onClick={()=>exception(active,"absent")}>Đánh dấu vắng</button>}</section>}
    {queue.data?.filter(p=>p.status==="absent").map(p=><p key={p.id}>Phiếu #{p.number} · Vắng <button className="ml-3 underline" disabled={!reason.trim() || cmd.busy || shift?.state!=="open"} onClick={()=>exception(p,"requeue")}>Xếp lại</button></p>)}
    <h2 className="text-xl font-semibold">Đang chờ</h2>
    <ul>{waiting?.map(p=><li key={p.id} className="border-b py-2">Phiếu #{p.number} · {p.service}</li>)}</ul>
    <button className={button} disabled={shift?.state!=="open" || cmd.busy || !!active || !waiting?.length} onClick={()=>void cmd.send(path+"/call",{},refresh,refresh)}>Gọi tiếp</button>
    <p role="status">{cmd.message || queue.error || shifts.error}</p></main>;
}
