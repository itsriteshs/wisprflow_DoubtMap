import Link from "next/link";
import { SystemStatus } from "@/components/system-status";

export default function Home() {
  return (
    <main className="mx-auto max-w-3xl px-5 py-12 sm:px-10 sm:py-20">
      <h1 className="text-4xl font-bold tracking-tight sm:text-5xl">DoubtMap</h1>
      <p className="mt-3 text-lg text-slate-700">A voice-first classroom feedback prototype.</p>

      <section aria-label="Classroom entry points" className="mt-9 grid gap-4 sm:grid-cols-2">
        <article className="rounded-xl border border-slate-200 bg-white p-5">
          <h2 className="text-lg font-semibold">Teacher</h2>
          <p className="mt-2 text-sm text-slate-700">Choose learning objectives and open a classroom lobby.</p>
          <Link href="/teacher/new" className="mt-4 inline-block rounded-md bg-emerald-800 px-3 py-2 text-sm font-medium text-white">Create a session</Link>
        </article>
        <article className="rounded-xl border border-slate-200 bg-white p-5">
          <h2 className="text-lg font-semibold">Student</h2>
          <p className="mt-2 text-sm text-slate-700">Enter a session code or follow your teacher’s link.</p>
          <Link href="/join" className="mt-4 inline-block rounded-md bg-emerald-800 px-3 py-2 text-sm font-medium text-white">Join a session</Link>
        </article>
      </section>

      <SystemStatus />
    </main>
  );
}
