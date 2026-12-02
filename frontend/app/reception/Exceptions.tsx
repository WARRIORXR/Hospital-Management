"use client";
import { useState } from "react";
import { Room, Ticket, useFeed, useCommand, ShiftState, shiftLabel } from "@/lib/dispatch";

type Entry = Ticket & {shift_id:number|null; version:number|null; state?:ShiftState};
export default function Exceptions({rooms,waiting,refresh}:{rooms:Room[];waiting:Ticket[];refresh:()=>void}) {
  const feed = useFeed<Entry[]>("/dispatch/assigned");
  const cmd = useCommand();
  const [entry, select] = useState<Entry|null>(null);
  const [dest, setDest] = useState<Room["shift"]>(null);
  const [reason, setReason] = useState("");
  const entries:Entry[] = [...feed.data ?? [], ...waiting.map(p=>({...p,shift_id:null,version:null}))];
  const options = rooms.filter(r=>r.shift?.state==="open" && r.shift.id!==entry?.shift_id && r.services.some(s=>s.code===entry?.service));
  function reset() { select(null); setDest(null); setReason(""); feed.refresh(); refresh(); }
  function submit(action:"transfer"|"cancel"|"requeue") {
    if (!entry || !reason.trim()) return;
    const path = action==="transfer" ? `/dispatch/tickets/${entry.id}/transfer` : `/dispatch/exceptions/${entry.id}/${action}`;
    const body = action==="transfer" ? {source_shift_id:entry.shift_id,source_version:entry.version,shift_id:dest?.id,version:dest?.version,reason}
      : {shift_id:entry.shift_id,version:entry.version,reason};
    void cmd.send(path,body,result=>{
      reset();
      cmd.setMessage(action==="transfer" ? `Đã chuyển #${result.number} đến ${result.room}.` : `Đã cập nhật phiếu #${result.number}.`);
    },reset);
  }
  return <section className="space-y-3 rounded-xl border bg-white p-5"><h2 className="text-xl font-semibold">Điều chỉnh lượt khám</h2>
    <label className="block">Phiếu cần xử lý <select value={entry?.id ?? ""} onChange={e=>{
      select(entries.find(x=>x.id===Number(e.target.value)) ?? null);setDest(null);setReason("");
    }}><option value="">Chọn phiếu</option>{entries.map(p=><option key={p.id} value={p.id}>#{p.number} · {p.service} · {p.room ?? "Chờ phân"} {p.state && shiftLabel[p.state]} {p.status==="absent" && "· Vắng"}</option>)}</select></label>
    {entry && <><label className="block">Lý do <input maxLength={500} className="rounded border p-2" value={reason} onChange={e=>setReason(e.target.value)}/></label>
      {entry.status==="waiting" && <><label>Ca thay thế <select value={dest?.id ?? ""} onChange={e=>setDest(options.find(r=>r.shift?.id===Number(e.target.value))?.shift ?? null)}>
        <option value="">Chọn ca</option>{options.map(r=><option key={r.code} value={r.shift!.id}>{r.code}</option>)}</select></label>
        <button className="mx-3 text-blue-700 disabled:text-slate-400" disabled={!dest || !reason.trim() || cmd.busy} onClick={()=>submit("transfer")}>Chuyển phòng</button></>}
      {entry.status==="absent" && <button disabled={!reason.trim() || cmd.busy} onClick={()=>submit("requeue")}>Xếp lại lượt vắng</button>}
      <button className="ml-3 text-red-700 disabled:text-slate-400" disabled={!reason.trim() || cmd.busy} onClick={()=>submit("cancel")}>Hủy phiếu</button>
    </>}<p role="status">{cmd.message || feed.error}</p>
  </section>;
}
