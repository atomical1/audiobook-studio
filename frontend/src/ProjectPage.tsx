import { useEffect, useState } from "react"
import { useMutation, useQuery } from "@tanstack/react-query"
import {
  AudioLines, BookOpen, ChevronRight, Disc3, FileText, Gauge, Headphones,
  ListMusic, Mic, Music, Settings, Timer,
} from "lucide-react"
import { active, api, batchSizes, disk, editor, summary, unassigned, type Job, type Project } from "./api"
import { ErrorNotice, Loading, queueUrl } from "./common"

const tools = [
  ["script", "Script", FileText],
  ["voices", "Voice Studio", Mic],
  ["review", "Audio review", Headphones],
  ["pace", "Pacing", Timer],
  ["sound", "Music & SFX", Music],
  ["master", "Mastering", Disc3],
  ["settings", "Book settings", Settings],
] as const

export function ProjectPage({ id, jobs }: { id: string; jobs: Job[] }) {
  const project = useQuery({ queryKey: ["book", id], queryFn: () => api.project(id) })
  const mine = jobs.filter(j => j.p === id)
  const state = mine.map(j => j.id + j.state).join(",")
  const { refetch } = project
  // Chapter checks read audio files. Repeat them on job transitions, not on each poll.
  useEffect(() => {
    if (state) refetch()
  }, [state, refetch])
  return <>
    <ErrorNotice error={project.error} />
    {project.isPending && <Loading />}
    {project.isError && <button onClick={() => refetch()}>Retry</button>}
    {project.data && <Overview book={project.data} busy={mine.some(j => active(j.state))} />}
  </>
}

function Overview({ book, busy }: { book: Project; busy: boolean }) {
  const [selected, setSelected] = useState(() => {
    const value = new URLSearchParams(window.location.search).get("selected")
    return new Set(value === null ? book.chapters.map(ch => ch.n) : value.split(",").map(Number))
  })
  const preferences = useQuery({ queryKey: ["preferences"], queryFn: api.preferences })
  const [override, setOverride] = useState<number>()
  const batch = override ?? preferences.data?.batch ?? 8
  const chapters = book.chapters.filter(ch => selected.has(ch.n))
  const numbers = chapters.map(ch => ch.n)
  const tool = (view: string, chapter?: number) => editor(book.id, view, chapter, numbers)
  const chosen = summary(chapters)
  const count = summary(book.chapters)
  const missing = unassigned(chapters)
  const all = chapters.length === book.chapters.length
  const sdpa = book.attention === "sdpa"
  const assigned = book.roles.filter(role => book.voices.some(v => v.id === book.cast[role] && v.available)).length
  const queue = useMutation({
    mutationFn: (kind: "render" | "benchmark" | "assemble") => api.enqueue(book.id, {
      kind, chapters: numbers, batch: sdpa ? batch : 1,
    }),
    onSuccess: () => window.location.assign(queueUrl),
  })
  const disabled = !chapters.length || busy || queue.isPending
  const ready = chosen.total === chosen.done && !chosen.bad && !chosen.inferred

  function toggle(n: number) {
    const next = new Set(selected)
    if (!next.delete(n)) next.add(n)
    setSelected(next)
  }

  return <>
    <div className="row heading">
      {book.cover ? <img alt="" className="cover" src={"/media/asset/" + book.cover} /> : <span className="cover"><BookOpen /></span>}
      <div>
        <div className="label">Project overview · Revision {book.rev}</div>
        <h1>{book.title}</h1>
        {book.author && <p>{book.author}</p>}
      </div>
    </div>
    <nav aria-label="Production tools" className="tools">
      {tools.map(([view, name, Icon]) => <a key={view} href={tool(view, chapters[0]?.n)}><Icon />{name}</a>)}
    </nav>
    <div className="panel stats">
      <div><div className="label">Chapters</div><strong>{book.chapters.length}</strong></div>
      <div><div className="label">Verified clips</div><strong>{count.done} / {count.total}</strong></div>
      <div><div className="label">Roles assigned</div><strong>{assigned} / {book.roles.length}</strong></div>
      <div><div className="label">Speaker checks</div><strong className={count.inferred ? "amber" : ""}>{count.inferred}</strong></div>
    </div>
    {busy && <a className="notice" href={queueUrl}><ListMusic />Work is queued or running. View job queue <ChevronRight /></a>}
    {!!book.skipped?.length && <p className="notice">
      {book.skipped.length} EPUB entries had no readable text. Check the manuscript before generation.
    </p>}
    {!busy && missing.length > 0 && <a className="notice" href={tool("voices")}>
      <Mic />Assign voices for {missing.slice(0, 3).join(", ")}{missing.length > 3 && " and " + (missing.length - 3) + " more"}. Open Voice Studio <ChevronRight />
    </a>}
    <section className="stack">
      <div className="between wrap">
        <h2>Chapters <span className="muted">· {chapters.length} selected</span></h2>
        <div className="row">
          <button onClick={() => setSelected(new Set(all ? [] : book.chapters.map(ch => ch.n)))}>{all ? "Clear selection" : "Select all"}</button>
          <button onClick={() => setSelected(new Set(book.chapters.filter(ch => ch.done < ch.total).map(ch => ch.n)))}>Select incomplete</button>
        </div>
      </div>
      <div className="chapters">
        {book.chapters.map(ch => <div key={ch.n} className={"chapter" + (selected.has(ch.n) ? " selected" : "")}>
          <label>
            <input type="checkbox" checked={selected.has(ch.n)} onChange={() => toggle(ch.n)} />
            <span>Chapter {ch.n}{ch.name && <small>{ch.name}</small>}</span>
          </label>
          <div>
            <small>{ch.done} / {ch.total} verified</small>
            <progress aria-label={"Chapter " + ch.n} max={ch.total} value={ch.done} />
          </div>
          <div>
            {!!ch.inferred && <a href={tool("script", ch.n)} className="amber">{ch.inferred} speaker checks</a>}
            {!!ch.bad && <a href={tool("review", ch.n)} className="amber">{ch.bad} need review</a>}
            {!ch.inferred && !ch.bad && ch.total === ch.done && <span className="green">Ready</span>}
            {!ch.inferred && !ch.bad && ch.total !== ch.done && <small>In progress</small>}
          </div>
          <a className="row" href={tool("script", ch.n)} aria-label={"Edit chapter " + ch.n}>Edit<ChevronRight /></a>
        </div>)}
      </div>
    </section>
    <div className="panel stack controls">
      <ErrorNotice error={queue.error} />
      <div className="between wrap">
        <strong>{chapters.length} selected · {chosen.total - chosen.done} missing clips</strong>
        {chosen.estimated > 0 && <small>Estimated new audio · {disk(chosen.estimated)}</small>}
        {chosen.total > 0 && !ready && <small>Complete audio and resolve reviews before assembly.</small>}
      </div>
      <div className="row wrap">
        <button className="primary" disabled={disabled || missing.length > 0 || chosen.total === chosen.done} onClick={() => queue.mutate("render")}>
          <AudioLines />Generate missing
        </button>
        {sdpa && <>
          <label className="row">Batch
            <select value={batch} onChange={e => setOverride(Number(e.target.value))}>
              {batchSizes.map(value => <option key={value} value={value}>{value || "Auto"}</option>)}
            </select>
          </label>
          <button disabled={disabled || missing.length > 0} onClick={() => queue.mutate("benchmark")}><Gauge />Benchmark</button>
        </>}
        <button disabled={disabled || !ready} onClick={() => queue.mutate("assemble")}><ListMusic />Assemble</button>
        <a className="textlink" href={tool("generate")}>Generation settings</a>
      </div>
    </div>
  </>
}
