"use client";
import { useFeed } from "@/lib/dispatch";

export default function Hall() {
  const feed = useFeed<{room:string;number:number}[]>("/dispatch/board",true);
  return <main lang="vi" className="min-h-screen bg-slate-950 p-10 text-white"><h1 className="mb-8 text-4xl font-bold">Bảng gọi số</h1>
    <div className="grid gap-4 sm:grid-cols-2" aria-live="polite">{!feed.error && feed.data?.map(x=><div className="rounded-xl bg-slate-800 p-8 text-4xl" key={x.room}>
      <strong>#{x.number}</strong> → {x.room}</div>)}</div>
    <p>{feed.error || (feed.data?.length===0 ? "Chưa có số đang gọi." : "")}</p></main>;
}
