"use client";
import { useEffect, useState } from "react";
import { Activity, Check, Clock3, ListOrdered, Megaphone, Radio, Stethoscope, UserRound } from "lucide-react";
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
  const absent = queue.data?.filter(p=>p.status==="absent") ?? [];
  const editable = shift && (shift.state==="open" || shift.state==="paused");
  const secondary = "inline-flex min-h-10 items-center justify-center gap-2 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50";
  const primary = "inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-white px-5 py-2 font-bold text-teal-950 hover:bg-teal-50 disabled:bg-teal-900 disabled:text-teal-200";
  const service = (code:string)=>({general:"Nội tổng quát",surgery:"Ngoại"}[code] ?? code);
  if (!allowed) return <main className="p-8"><Link href="/login/room" className="text-teal-800 underline">Đăng nhập phòng khám</Link></main>;

  return <main lang="vi" className="min-h-screen bg-slate-50 text-slate-900">
    <header className="border-b border-slate-200 bg-white"><div className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-5 py-4">
      <div className="flex items-center gap-3"><span className="rounded-lg bg-teal-800 p-2 text-white"><Activity size={21}/></span>
      <strong className="text-lg tracking-tight">QueueLess</strong><span className="hidden border-l border-slate-300 pl-3 text-sm text-slate-600 sm:inline">Điều phối ngoại trú</span></div>
      <span className="flex items-center gap-2 text-sm"><UserRound size={16}/>{session.name}</span>
    </div></header>
    <div className="mx-auto max-w-6xl px-5 py-7 md:py-10">
      <div className="mb-6 flex flex-wrap items-end justify-between gap-4"><div><p className="mb-1 text-sm font-semibold text-teal-800">{shift ? "Phòng "+shift.room : "Phòng khám"}</p>
      <h1 className="text-3xl font-bold tracking-tight md:text-4xl">Hàng đợi phòng khám</h1></div>
      <label className="grid gap-1 text-sm font-medium text-slate-600">Ca của tôi
        <select className="min-w-44 rounded-lg border border-slate-300 px-3 py-2" value={shift?.id ?? ""} onChange={e=>{
          choose(Number(e.target.value));setReason("");signalStatus("");cmd.setMessage("");window.history.replaceState(null,"","?shift="+e.target.value);
        }}>{shifts.data?.map(s=><option key={s.id} value={s.id}>{s.room} · ca {s.id}</option>)}</select></label></div>
      <p role="status" className="mb-3 text-sm font-semibold text-teal-900 empty:hidden">{cmd.message || queue.error || shifts.error}</p>
      {!shift ? <p>{shifts.data ? "Chưa được phân ca." : "Đang tải ca trực…"}</p> :
      <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1.85fr)_minmax(280px,1fr)]">
        <div className="grid gap-5">
          <section className="rounded-2xl bg-teal-950 p-6 text-white md:p-8">
            <h2 className="flex items-center gap-2 text-sm font-semibold text-teal-200"><Stethoscope size={18}/> Vị trí khám</h2>
            <div className="my-5"><p className="text-3xl font-bold tracking-tight">{active ? "Phiếu #"+active.number : queue.data ? "Vị trí trống" : "Đang tải…"}</p>
            <p className="mt-2 text-sm text-teal-100">{active ? (active.status==="called"?"Đã gọi · Chờ người bệnh vào phòng":"Đang khám")+" · "+service(active.service)
              : waiting?.length ? "Tiếp theo · Phiếu #"+waiting[0].number : queue.data ? "Chưa có người bệnh trong hàng chờ." : ""}</p></div>
            {active ? <button className={primary} disabled={cmd.busy} onClick={()=>void cmd.send(path+"/tickets/"+active.id+"/"+(active.status==="called"?"start":"complete"),{},refresh)}>
              <Check size={17}/>{active.status==="called"?"Bắt đầu khám":"Hoàn tất khám"}</button>
            : <button className={primary} disabled={shift.state!=="open" || cmd.busy || !waiting?.length} onClick={()=>void cmd.send(path+"/call",{},refresh,refresh)}>
              <Megaphone size={17}/>Gọi tiếp</button>}
          </section>
          <section className="rounded-2xl border border-slate-200 bg-white">
            <h2 className="flex items-center gap-3 border-b border-slate-100 px-5 py-4 text-lg font-bold">Danh sách chờ <span className="rounded-md bg-slate-100 px-2 py-0.5 text-sm">{waiting?.length ?? "…"}</span></h2>
            {waiting?.length ? <ol className="divide-y divide-slate-100">{waiting.map((p,i)=><li key={p.id} className="flex items-center justify-between gap-3 px-5 py-4">
              <div><strong>Phiếu #{p.number}</strong><p className="text-sm text-slate-600">{service(p.service)}</p></div>{i===0 && <span className="text-sm font-medium text-teal-800">Tiếp theo</span>}</li>)}</ol>
            : <div className="flex items-center gap-4 px-5 py-7 text-sm text-slate-600"><ListOrdered className="text-slate-400"/>{queue.data?"Danh sách đang trống.":"Đang đọc danh sách…"}</div>}
          </section>
          {(active?.status==="called" || absent.length>0) && <section className="grid gap-3 rounded-2xl border border-slate-200 bg-white p-5"><h2 className="font-bold">Xử lý lượt vắng</h2>
            <label className="grid gap-2 text-sm">Lý do vắng hoặc xếp lại<input className="rounded-lg border border-slate-300 p-2" maxLength={500} value={reason} onChange={e=>setReason(e.target.value)}/></label>
            {active?.status==="called" && <button className={secondary} disabled={!reason.trim() || cmd.busy} onClick={()=>exception(active,"absent")}>Đánh dấu vắng</button>}
            {absent.map(p=><div key={p.id} className="flex items-center justify-between">Phiếu #{p.number}<button className={secondary} disabled={!reason.trim() || cmd.busy || shift.state!=="open"} onClick={()=>exception(p,"requeue")}>Xếp lại</button></div>)}</section>}
        </div>
        <aside className="grid gap-5"><section className="rounded-2xl border border-slate-200 bg-white p-5">
          <h2 className="mb-4 flex items-center gap-2 text-lg font-bold"><Clock3 size={18}/>Quản lý ca</h2>
          <div className="flex items-center justify-between border-y border-slate-100 py-3 text-sm"><span>Trạng thái ca</span><strong className="rounded-md bg-slate-100 px-2 py-1">{shiftLabel[shift.state]}</strong></div>
          {editable && <div className="mt-4 flex flex-wrap gap-2">{(["open","paused","closed"] as const).map(state=><button key={state} className={secondary} disabled={cmd.busy || (state==="paused" && shift.state==="paused")}
            onClick={()=>void cmd.send(path+"/state",{state,version:shift.version},()=>{refresh();cmd.setMessage("Đã ghi nhận trạng thái ca.");},refresh)}>
            {{open:"Báo có mặt",paused:"Tạm ngừng",closed:"Đóng ca"}[state]}</button>)}</div>}</section>
          <section className="rounded-2xl border border-slate-200 bg-white p-5"><h2 className="flex items-center gap-2 text-lg font-bold"><Radio size={18}/>Tín hiệu bản sao số</h2>
          <p className="my-4 border-l-2 border-teal-600 pl-3 text-sm">{signalMessage || "Đang kiểm tra tín hiệu…"}</p>
          {editable && <button className={secondary} onClick={async ()=>{
            try {const res=await portalFetch("/twin/shifts/"+shift.id+"/signal?confirm=true",{method:"POST"});signalStatus(res.ok?"Đã xác minh":"Chưa xác minh được ca");}
            catch {signalStatus("Mất tín hiệu máy phòng");}
          }}>Tôi đã đối chiếu hàng chờ và người trong phòng</button>}</section>
        </aside></div>}
    </div></main>;
}
