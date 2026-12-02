"use client";

import { useState } from "react";
import Link from "next/link";
import { ArrowLeft, ArrowRight, Check, DoorOpen, Ticket } from "lucide-react";
import rooms from "./rooms.sample.json";

const tickets = [
  { code: "N042", service: "general", name: "Nội tổng quát" },
  { code: "G043", service: "surgery", name: "Ngoại" },
];

const panel = "rounded-2xl border border-slate-200 bg-white p-5 shadow-sm";
const option = "flex cursor-pointer items-center gap-3 rounded-xl border border-slate-200 p-4 has-checked:border-blue-600 has-checked:bg-blue-50";

export default function ReceptionPage() {
  const [ticketCode, selectTicket] = useState(tickets[0].code);
  const [roomCode, selectRoom] = useState("");
  const [assigned, setAssigned] = useState<Record<string, string>>({});
  const [receipt, setReceipt] = useState("");
  const waiting = tickets.filter(ticket => !assigned[ticket.code]);
  const ticket = waiting.find(item => item.code === ticketCode);
  const eligible = rooms.filter(room => room.shift && room.services.some(s => s.code === ticket?.service));
  const room = eligible.find(item => item.code === roomCode);

  function confirm() {
    if (!ticket || !room) return;
    setAssigned({ ...assigned, [ticket.code]: room.code });
    setReceipt(`Đã phân phiếu ${ticket.code} đến phòng ${room.code} trong bản mẫu.`);
    selectTicket(waiting.find(item => item.code !== ticket.code)?.code ?? "");
    selectRoom("");
  }

  return (
    <main lang="vi" className="min-h-screen bg-slate-50 text-slate-950">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-5 py-4">
          <Link href="/sections" className="inline-flex items-center gap-2 text-sm font-semibold text-slate-700">
            <ArrowLeft size={16} /> Cổng QueueLess
          </Link>
          <span className="text-sm text-slate-500">Dữ liệu mô phỏng</span>
        </div>
      </header>
      <div className="mx-auto max-w-6xl px-5 py-10">
        <h1 className="mb-8 text-3xl font-bold tracking-tight">Quầy phân phòng</h1>
        <div className="grid items-start gap-4 md:grid-cols-3">
          <section className={panel} aria-labelledby="waiting">
            <h2 id="waiting" className="mb-4 flex items-center gap-2 text-lg font-semibold"><Ticket size={19} /> Phiếu chờ phân</h2>
            <div className="space-y-2">
              {waiting.map(item => (
                <label key={item.code} className={option}>
                  <input type="radio" name="ticket" checked={ticket?.code === item.code}
                    onChange={() => { selectTicket(item.code); selectRoom(""); }} />
                  <span><strong className="block">{item.code}</strong><span className="text-sm text-slate-600">{item.name}</span></span>
                </label>
              ))}
              {waiting.length === 0 && <p className="text-sm text-slate-600">Đã phân hết phiếu mẫu.</p>}
            </div>
          </section>
          <section className={panel} aria-labelledby="rooms">
            <h2 id="rooms" className="mb-4 flex items-center gap-2 text-lg font-semibold"><DoorOpen size={19} /> Phòng có thể chọn</h2>
            <div className="space-y-2">
              {eligible.map(item => (
                <label key={item.code} className={option}>
                  <input type="radio" name="room" checked={roomCode === item.code} onChange={() => selectRoom(item.code)} />
                  <span><strong className="block">{item.code}</strong><span className="text-sm text-slate-600">{item.shift.doctor_name}</span></span>
                </label>
              ))}
              {eligible.length === 0 && <p className="text-sm text-slate-600">{ticket ? "Chưa có phòng phù hợp." : "Chưa chọn phiếu."}</p>}
            </div>
          </section>
          <section className={panel} aria-labelledby="confirm">
            <h2 id="confirm" className="mb-4 text-lg font-semibold">Xác nhận phân phòng</h2>
            <dl className="grid grid-cols-2 gap-y-3 text-sm">
              <dt>Phiếu</dt><dd className="text-right font-semibold">{ticket?.code ?? "—"}</dd>
              <dt>Dịch vụ</dt><dd className="text-right">{ticket?.name ?? "—"}</dd>
              <dt>Phòng đích</dt><dd className="text-right font-semibold">{room?.code ?? "Chưa chọn"}</dd>
            </dl>
            <button type="button" onClick={confirm} disabled={!room} className="mt-6 flex w-full items-center justify-center gap-2 rounded-xl bg-blue-700 p-3 text-sm font-bold text-white disabled:bg-slate-200 disabled:text-slate-500">
              Xác nhận phiếu mẫu <ArrowRight size={16} />
            </button>
          </section>
        </div>
        <div role="status" className="mt-5 flex items-center gap-2 text-sm font-medium text-emerald-800">
          {receipt && <><Check size={17} /> {receipt}</>}
        </div>
      </div>
    </main>
  );
}
