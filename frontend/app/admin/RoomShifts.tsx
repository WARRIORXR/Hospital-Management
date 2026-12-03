"use client";

import { FormEvent, useState } from "react";
import { portalFetch } from "@/lib/auth";
import { Room, useFeed } from "@/lib/dispatch";

type Shift = { id: number; doctor_name: string; starts_at: string; ends_at: string };
const field = "block w-full rounded-lg border border-slate-300 bg-white p-2";

export default function RoomShifts() {
  const rooms = useFeed<Room[]>("/rooms");
  const doctors = useFeed<{id: number; name: string}[]>("/doctors");
  const [choice, choose] = useState("");
  const room = choice || rooms.data?.[0]?.code || "";
  const path = room ? "/rooms/" + encodeURIComponent(room) + "/shifts" : null;
  const shifts = useFeed<Shift[]>(path);
  const [message, report] = useState("");
  const [saving, save] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!path || saving) return;
    const form = new FormData(event.currentTarget);
    const start = new Date(String(form.get("start")));
    const end = new Date(String(form.get("end")));
    if (!(end > start)) {
      report("Giờ kết thúc phải sau giờ bắt đầu.");
      return;
    }
    save(true);
    report("");
    try {
      const response = await portalFetch(path, {
        method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({doctor_id: Number(form.get("doctor")), starts_at: start.toISOString(), ends_at: end.toISOString()})
      });
      if (response.status === 409) report("Phòng đã có ca trong khoảng giờ này. Hãy chọn giờ khác.");
      else if (response.ok) report("Đã tạo ca cho " + room + ".");
      else report("Không tạo được ca. Kiểm tra quyền đăng nhập và thông tin ca.");
      shifts.refresh();
    } catch {
      report("Mất kết nối. Kiểm tra lịch phòng trước khi gửi lại.");
    } finally {
      save(false);
    }
  }

  return <section lang="vi" className="space-y-4 rounded-2xl border bg-white p-5">
    <h2 className="text-xl font-bold">Mở ca phòng khám</h2>
    <form onSubmit={submit}>
      <fieldset disabled={saving} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <label>Phòng<select required className={field} value={room} onChange={e=>{choose(e.target.value);report("");}}>
          {rooms.data?.map(r=><option key={r.code}>{r.code}</option>)}</select></label>
        <label>Bác sĩ trực<select name="doctor" required defaultValue="" className={field}>
          <option value="" disabled>Chọn bác sĩ</option>
          {doctors.data?.map(d=><option key={d.id} value={d.id}>{d.name}</option>)}</select></label>
        <label>Bắt đầu <input name="start" type="datetime-local" required className={field}/></label>
        <label>Kết thúc <input name="end" type="datetime-local" required className={field}/></label>
      </fieldset>
      <button disabled={saving || !room || !doctors.data?.length} className="mt-3 rounded-lg bg-blue-700 px-5 py-2 font-semibold text-white disabled:opacity-50">Tạo ca</button>
    </form>
    <p role="status">{message || shifts.error || rooms.error || doctors.error}</p>
    <h3 className="font-semibold">Ca hiện tại và sắp tới · {room}</h3>
    {shifts.data?.length === 0 && <p>Chưa có ca.</p>}
    <ul>{shifts.data?.map(s=><li key={s.id}>{s.doctor_name} · {new Date(s.starts_at).toLocaleString("vi-VN")} – {new Date(s.ends_at).toLocaleString("vi-VN")}</li>)}</ul>
  </section>;
}
