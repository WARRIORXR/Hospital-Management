"use client";
import { FormEvent, useState } from "react";
import Link from "next/link";
import { usePortalSession } from "@/lib/auth";
import { Room, Ticket, useFeed, useCommand } from "@/lib/dispatch";
import Exceptions from "./Exceptions";

const field = "block w-full rounded-lg border border-slate-300 bg-white p-2";
const panel = "space-y-4 rounded-xl border border-slate-200 bg-white p-5";
const button = "rounded-lg bg-blue-700 px-4 py-2 font-semibold text-white disabled:opacity-40";

export default function ReceptionPage() {
  const session = usePortalSession();
  const allowed = session?.role === "reception";
  const rooms = useFeed<Room[]>(allowed ? "/rooms" : null);
  const waiting = useFeed<Ticket[]>(allowed ? "/dispatch/waiting" : null);
  const cmd = useCommand();
  const [selected, choose] = useState<number | null>(null);
  const [target, setTarget] = useState<{id:number; version:number} | null>(null);
  const services = new Map(rooms.data?.flatMap(r => r.services.map(s => [s.code,s.name] as const)));
  const ticket = waiting.data?.find(p => p.id === selected);
  const eligible = rooms.data?.filter(r => r.shift?.state === "open" && r.services.some(s => s.code === ticket?.service)) ?? [];
  const room = eligible.find(r => r.shift?.id === target?.id && r.shift?.version === target?.version);
  function issue(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const values = Object.fromEntries(new FormData(form));
    void cmd.send("/dispatch/tickets", {...values, age:Number(values.age)}, result => {
      choose(result.id); setTarget(null); waiting.refresh(); form.reset();
      cmd.setMessage(`Đã cấp phiếu #${result.number}, đang chờ phân phòng.`);
    });
  }
  if (!allowed) return <main className="p-8"><Link className="text-blue-700 underline" href="/login/reception">Đăng nhập quầy tiếp nhận</Link></main>;
  return <main lang="vi" className="min-h-screen bg-slate-50 p-6 text-slate-900">
    <div className="mx-auto max-w-6xl space-y-5"><h1 className="text-3xl font-bold">Quầy phân phòng</h1>
      <div className="grid gap-4 md:grid-cols-3">
        <form onSubmit={issue} className={panel}><h2 className="text-xl font-semibold">Cấp phiếu</h2>
          <label className="block">Họ tên<input className={field} name="name" required maxLength={120}/></label>
          <label className="block">Tuổi<input className={field} name="age" type="number" min="1" max="120" required/></label>
          <label className="block">Điện thoại<input className={field} name="phone" type="tel" pattern="[0-9]{10}" required/></label>
          <label className="block">Dịch vụ<select className={field} name="service" required>{Array.from(services, ([code,name]) => <option key={code} value={code}>{name}</option>)}</select></label>
          <label className="block">Ưu tiên<select className={field} name="priority">{Object.entries({regular:"Thông thường",follow_up:"Tái khám",elderly:"Người cao tuổi",pregnant:"Thai phụ",emergency:"Khẩn"}).map(([code,name]) => <option key={code} value={code}>{name}</option>)}</select></label>
          <button className={button} disabled={cmd.busy || !services.size}>Cấp phiếu</button>
        </form>
        <section className={panel}><h2 className="text-xl font-semibold">Phiếu chờ phân</h2>
          {waiting.data?.map(t => <label className="block" key={t.id}><input name="ticket" type="radio" checked={selected===t.id} onChange={()=>{choose(t.id);setTarget(null);}}/> #{t.number} · {services.get(t.service) ?? t.service}</label>)}
          {waiting.data?.length === 0 && <p>Chưa có phiếu chờ phân.</p>}
        </section>
        <section className={panel}><h2 className="text-xl font-semibold">Phòng tiếp nhận</h2>
          {ticket && <p>Phiếu #{ticket.number} · {services.get(ticket.service)}</p>}
          {eligible.map(r => <label key={r.code} className="block"><input type="radio" name="room" checked={room?.code===r.code} onChange={()=>setTarget(r.shift)}/> {r.code}</label>)}
          {ticket && !eligible.length && <p>Chưa có ca phù hợp.</p>}
          <button className={button} disabled={!ticket || !room || cmd.busy} onClick={()=> {
            if (ticket && target) void cmd.send(`/dispatch/tickets/${ticket.id}/assign`, {shift_id:target.id,version:target.version}, result=>{
              cmd.setMessage(`Đã phân phiếu #${result.number} đến ${result.room}.`); choose(null); setTarget(null); waiting.refresh(); rooms.refresh();
            },()=>{setTarget(null);waiting.refresh();rooms.refresh();});
          }}>Xác nhận phân phòng</button>
        </section>
      </div><p role="status">{cmd.message || waiting.error || rooms.error}</p>
      <Link className="block font-semibold text-teal-800 underline" href="/reception/twin">Mở bản sao số khu khám →</Link>
      <Exceptions rooms={rooms.data ?? []} waiting={waiting.data ?? []} refresh={()=>{waiting.refresh();rooms.refresh();}} />
      <Link className="text-blue-700 underline" href="/hall">Mở bảng gọi số</Link>
    </div>
  </main>;
}
