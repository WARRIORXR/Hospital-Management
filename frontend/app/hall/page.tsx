"use client";

import { useEffect, useState } from "react";
import { Activity, ArrowRight, Armchair, Clock3, Info, Radio, WifiOff } from "lucide-react";
import { useFeed } from "@/lib/dispatch";

const clock = new Intl.DateTimeFormat("vi-VN", {hour:"2-digit", minute:"2-digit", timeZone:"Asia/Ho_Chi_Minh"});
const calendar = new Intl.DateTimeFormat("vi-VN", {weekday:"long", day:"2-digit", month:"2-digit", timeZone:"Asia/Ho_Chi_Minh"});

export default function Hall() {
  const {data, error} = useFeed<{room:string;number:number}[]>("/dispatch/board",true);
  const [now, setNow] = useState<Date|null>(null);
  useEffect(()=>{
    const update = () => setNow(new Date());
    update();
    const timer = setInterval(update,10000);
    return () => clearInterval(timer);
  },[]);
  const calls = error ? undefined : data;
  const Icon = error ? WifiOff : data ? Armchair : Clock3;
  return <main lang="vi" className="min-h-screen bg-[#edf4f3] text-teal-950">
    <header className="border-b border-teal-900/10 bg-white">
      <div className="mx-auto flex max-w-7xl items-center justify-between px-5 py-4 sm:px-10">
        <div className="flex items-center gap-3"><Activity size={36} className="rounded-xl bg-teal-800 p-2 text-white"/>
          <strong className="text-xl tracking-tight">QueueLess</strong><span className="hidden border-l border-slate-300 pl-3 text-slate-600 sm:inline">Khám ngoại trú</span></div>
        {now && <div className="text-right"><time className="block text-2xl font-bold tabular-nums">{clock.format(now)}</time><span className="text-sm text-slate-600">{calendar.format(now)}</span></div>}
      </div>
    </header>
    <div className="mx-auto max-w-7xl px-4 py-6 sm:px-10 sm:py-10">
      <section className="overflow-hidden rounded-3xl bg-white shadow-sm ring-1 ring-teal-900/10">
        <header className="flex flex-wrap items-center justify-between gap-4 bg-teal-950 px-6 py-7 text-white sm:px-10 sm:py-9">
          <div><p className="mb-2 text-base font-medium text-teal-200">Khu chờ khám</p>
            <h1 className="text-4xl font-bold tracking-tight sm:text-5xl">Bảng gọi số</h1></div>
          <span className="flex items-center gap-2 rounded-full border border-teal-600 px-4 py-2 text-sm font-semibold">
            <Radio size={17}/>{error?"Gián đoạn kết nối":data?"Đang cập nhật":"Đang kết nối"}</span></header>
        <div aria-live="polite">
          {calls?.length ? <table className="w-full table-fixed text-left">
            <thead className="bg-teal-50 text-sm uppercase tracking-wider text-teal-800"><tr>
              <th className="px-6 py-4 sm:px-10">Số phiếu</th><th className="px-4 py-4">Mời đến phòng</th></tr></thead>
            <tbody className="divide-y divide-slate-200">{calls.map(call=><tr key={call.room}>
              <td className="px-6 py-6 text-4xl font-bold tabular-nums sm:px-10 sm:text-7xl">#{call.number}</td>
              <td className="px-4 py-6 text-4xl font-bold text-teal-700 sm:text-6xl"><span className="flex items-center gap-2"><ArrowRight className="hidden sm:inline"/>{call.room}</span></td>
            </tr>)}</tbody></table> :
          <div className="grid min-h-64 place-content-center justify-items-center gap-4 px-6 py-10 text-center sm:min-h-80">
            <div className="rounded-2xl bg-teal-50 p-5 text-teal-700"><Icon size={40} strokeWidth={1.6}/></div>
            <h2 className="text-2xl font-bold sm:text-3xl">{error?"Tạm mất kết nối":data?"Chưa có số đang gọi":"Đang tải bảng gọi số"}</h2>
            <p className="max-w-md text-slate-600">{error?"Bảng sẽ tự kết nối lại. Vui lòng liên hệ quầy nếu cần hỗ trợ.":data?"Vui lòng ngồi chờ. Số phiếu và phòng khám sẽ xuất hiện khi đến lượt.":"Vui lòng đợi trong giây lát."}</p>
          </div>}
        </div></section>
      <p className="mt-5 flex items-center gap-3 px-2 text-slate-700"><Info size={19} className="shrink-0 text-teal-700"/>Khi thấy số phiếu của mình, vui lòng đến đúng phòng hiển thị.</p>
    </div></main>;
}
